"""Sample questions for the agent: `uv run chat-eval --base-url …` (S20).

Asks every question of `chat_eval_questions.json` as the account of its role,
each in a new conversation of a running backend with the model assigned to
chat (after hr-ai's `chat_eval`). A question may attach files from
`chat_eval_files/`. Then it reads the saved turn and scores it:

- tool: every tool in `expect.tools` was called (no tool at all when it is
  `[]`; no constraint when it is missing), or one of `expect.any` (or none,
  with `allow_none`), with the arguments of `expect.args`, no tool of
  `expect.not_tools`, and the answer matches every regex of `expect.answer`;
  `expect.ask` wants a question back (`ask_user`);
- links: every link of the answer (web or app path) came from a tool result;
- language: Chinese characters or snake_case field names in the answer.
  Reported, not scored.

Prints one line per question and the totals (right rate, tool calls, tokens,
time), and writes everything to `--out` (JSON) to compare runs after a
prompt, model or tool change. Use a test account: its conversations stay.
"""

import argparse
import asyncio
import base64
import json
import re
import statistics
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
from uuid_utils.compat import uuid7

API = "/api/v1"
#: Never counted as the answer's tool; `expect.args` can still check them.
NEUTRAL_TOOLS = frozenset({"ask_user", "read_skill"})
QUESTIONS = Path(__file__).with_name("chat_eval_questions.json")
FILES = Path(__file__).with_name("chat_eval_files")
CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".png": "image/png",
    ".txt": "text/plain",
    ".csv": "text/csv",
}
HAN = re.compile(r"[㐀-鿿]")
#: snake_case words outside links and code: field names of a tool result.
FIELD_NAME = re.compile(r"(?<![/\w])[a-z]+(?:_[a-z]+)+(?![\w/])")
LINK = re.compile(r"\]\([^)]*\)|https?://\S+")
#: Links of a markdown answer: `[text](target)`.
MARKDOWN_LINK = re.compile(r"\]\(([^)\s]+)\)")


async def _stream(client: httpx.AsyncClient, url: str, headers, payload):
    """POST an SSE route; the events it sent."""
    events = []
    async with client.stream(
        "POST", url, json=payload, headers={**headers, "Accept": "text/event-stream"}
    ) as response:
        if response.status_code != 200:
            await response.aread()
            raise RuntimeError(f"{response.status_code} {response.text[:200]}")
        async for line in response.aiter_lines():
            if line.startswith("data:"):
                events.append(json.loads(line[5:]))
    return events


#: A question may take a whole turn (TURN_TIMEOUT_SECONDS, 10 minutes) plus
#: its uploads: one starts only with a token valid at least this long.
TOKEN_MARGIN_SECONDS = 11 * 60


def _expires_at(token: str) -> float:
    """When an access token ends (its unverified `exp`); now if unreadable."""
    try:
        payload = token.split(".")[1]
        claims = json.loads(
            base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        )
        return float(claims["exp"])
    except (IndexError, KeyError, TypeError, ValueError):
        return time.time()


class _Sessions:
    """A signed-in session per role, signed in again before its access token
    (15 minutes by default) would end during a question."""

    def __init__(self, client, accounts: dict[str, str], password: str) -> None:
        self.client = client
        self.accounts = accounts
        self.password = password
        self.held: dict[str, tuple[tuple[dict, str], float]] = {}
        self.lock = asyncio.Lock()

    async def get(self, role: str) -> tuple[dict, str]:
        async with self.lock:
            held = self.held.get(role)
            if held is None or held[1] - time.time() < TOKEN_MARGIN_SECONDS:
                session = await _login(self.client, self.accounts[role], self.password)
                token = session[0]["Authorization"].removeprefix("Bearer ")
                held = (session, _expires_at(token))
                self.held[role] = held
            return held[0]


async def _login(client, email: str, password: str) -> tuple[dict, str]:
    """Bearer headers and the account's personal workspace."""
    login = await client.post(
        f"{API}/auth/login", json={"email": email, "password": password}
    )
    login.raise_for_status()
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    spaces = await client.get(f"{API}/workspaces", headers=headers)
    spaces.raise_for_status()
    personal = next(w for w in spaces.json()["data"] if w["kind"] == "personal")
    return headers, personal["id"]


async def _upload(client, headers, workspace: str, name: str) -> str:
    """The browser's three steps for one file of `chat_eval_files/`."""
    data = (FILES / name).read_bytes()
    declared = {
        "original_name": name,
        "content_type": CONTENT_TYPES[Path(name).suffix.lower()],
        "size_bytes": len(data),
    }
    created = await client.post(
        f"{API}/workspaces/{workspace}/uploads", json=declared, headers=headers
    )
    created.raise_for_status()
    ticket = created.json()
    put = await client.put(
        ticket["upload"]["url"], content=data, headers=ticket["upload"]["headers"]
    )
    put.raise_for_status()
    done = await client.post(
        f"{API}/workspaces/{workspace}/uploads/{ticket['file_id']}/complete",
        json=declared,
        headers=headers,
    )
    done.raise_for_status()
    return ticket["file_id"]


def _tool_calls(content: list[dict]) -> list[dict[str, Any]]:
    """Each tool call of an assistant turn: name, arguments, result, error."""
    results = {m.get("toolCallId"): m for m in content if m.get("role") == "tool"}
    calls = []
    for message in content:
        for call in message.get("toolCalls") or []:
            function = call.get("function") or {}
            try:
                args = json.loads(function.get("arguments") or "{}")
            except ValueError:
                args = {"_raw": function.get("arguments")}
            result = results.get(call.get("id")) or {}
            calls.append(
                {
                    "name": function.get("name"),
                    "args": args,
                    "error": bool(result.get("error")),
                    "result": result.get("content"),
                }
            )
    return calls


def _answer(content: list[dict]) -> str:
    """The text the assistant wrote, notes between tool calls included."""
    parts = [
        m["content"]
        for m in content
        if m.get("role") == "assistant" and isinstance(m.get("content"), str)
    ]
    return "\n".join(part for part in parts if part.strip())


def _invented_links(calls: list[dict], answer: str) -> list[str]:
    """Links of the answer that no tool result gave (the prompt forbids
    writing a link the tools did not give)."""
    given = " ".join(str(call["result"] or "") for call in calls)
    return sorted(
        {
            link
            for link in MARKDOWN_LINK.findall(answer)
            if link.split("#")[0].rstrip("/") not in given
        }
    )


def _language(answer: str) -> list[str]:
    text = LINK.sub(" ", answer)
    text = re.sub(r"`[^`]*`", " ", text)
    flags = sorted(set(FIELD_NAME.findall(text)))
    if HAN.search(text):
        flags.append("chữ Hán")
    return flags


def _matches(expected: Any, actual: Any) -> bool:
    """`actual` holds `expected`: equal, a list containing it, or a dict
    holding every expected key; text matches ignoring case."""
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(
            _matches(value, actual.get(key)) for key, value in expected.items()
        )
    if isinstance(expected, list):
        items = actual if isinstance(actual, list) else [actual]
        return all(any(_matches(e, a) for a in items) for e in expected)
    if isinstance(expected, str) and isinstance(actual, str):
        return expected.casefold() in actual.casefold()
    return expected == actual


def score(question: dict, calls: list[dict], answer: str) -> list[str]:
    """What the turn got wrong against `expect` (empty: right)."""
    expect = question.get("expect", {})
    names = [call["name"] for call in calls if call["name"] not in NEUTRAL_TOOLS]
    wrong = []
    wanted = expect.get("tools")
    either = expect.get("any", [])
    if either:
        if not set(either) & set(names) and not (
            expect.get("allow_none") and not names
        ):
            wrong.append(f"none of {either}")
    elif wanted == [] and names:
        wrong.append(f"no tool expected, called {names}")
    for tool in wanted or []:
        if tool not in names:
            wrong.append(f"missing {tool}")
    for tool in expect.get("not_tools", []):
        if tool in names:
            wrong.append(f"called {tool}")
    for tool, args in (expect.get("args") or {}).items():
        if not any(c["name"] == tool and _matches(args, c["args"]) for c in calls):
            wrong.append(f"{tool} args ≠ {args}")
    for pattern in expect.get("answer", []):
        if not re.search(pattern, answer, re.IGNORECASE):
            wrong.append(f"answer lacks /{pattern}/")
    wrong += [f"invented link {link}" for link in _invented_links(calls, answer)]
    return wrong


async def _ask(client, session, question: dict) -> dict[str, Any]:
    headers, workspace = session
    started = time.monotonic()
    created = await client.post(
        f"{API}/workspaces/{workspace}/conversations", json={}, headers=headers
    )
    created.raise_for_status()
    conversation = created.json()["id"]
    file_ids = [
        await _upload(client, headers, workspace, name)
        for name in question.get("files", [])
    ]
    payload = {
        "parent_turn_id": None,
        "turn": {"id": str(uuid7()), "text": question["text"], "file_ids": file_ids},
    }
    events = await _stream(
        client, f"{API}/conversations/{conversation}/turns", headers, payload
    )
    seconds = time.monotonic() - started
    turns = await client.get(
        f"{API}/conversations/{conversation}/turns", headers=headers
    )
    turns.raise_for_status()
    turn = turns.json()["data"][-1]
    if turn["status"] == "requires_action":
        # A question back: end the turn so nothing is left waiting.
        await client.post(
            f"{API}/conversations/{conversation}/turns/{turn['id']}/stop",
            headers=headers,
        )
    usage = [
        u
        for e in events
        if e.get("type") == "RUN_FINISHED"
        for u in e.get("usage") or []
    ]
    calls = _tool_calls(turn["content"])
    answer = _answer(turn["content"])
    asked = (
        any(call["name"] == "ask_user" for call in calls)
        or turn["status"] == "requires_action"
    )
    wrong = score(question, calls, answer)
    if question.get("expect", {}).get("ask") and not asked:
        wrong.append("expected ask_user")
    return {
        "id": question["id"],
        "role": question["role"],
        "text": question["text"],
        "status": turn["status"],
        "right": not wrong and turn["status"] != "failed",
        "wrong": wrong + (["turn failed"] if turn["status"] == "failed" else []),
        "tools": [
            {
                **{k: c[k] for k in ("name", "args", "error")},
                "result": c["result"][:1500]
                if isinstance(c["result"], str)
                else c["result"],
            }
            for c in calls
        ],
        "language": _language(answer),
        "asked": asked,
        "seconds": round(seconds, 1),
        "input_tokens": sum(
            u.get("inputTokens") or u.get("input_tokens") or 0 for u in usage
        ),
        "output_tokens": sum(
            u.get("outputTokens") or u.get("output_tokens") or 0 for u in usage
        ),
        "answer": answer,
    }


def _report(results: list[dict]) -> dict[str, Any]:
    done = [r for r in results if "error" not in r]
    right = sum(r["right"] for r in done)
    calls = [len([t for t in r["tools"] if t["name"] != "ask_user"]) for r in done]

    def mean(key: str) -> int:
        return round(statistics.mean([r[key] for r in done])) if done else 0

    summary = {
        "questions": len(results),
        "failed_to_run": len(results) - len(done),
        "right": right,
        "right_rate": round(right / len(done), 3) if done else 0,
        "language_flagged": sum(bool(r["language"]) for r in done),
        "tool_calls_mean": round(statistics.mean(calls), 2) if calls else 0,
        "seconds_p50": round(statistics.median([r["seconds"] for r in done]), 1)
        if done
        else 0,
        "seconds_max": max((r["seconds"] for r in done), default=0),
        "input_tokens_mean": mean("input_tokens"),
        "output_tokens_mean": mean("output_tokens"),
    }
    for r in results:
        if "error" in r:
            print(f"{r['id']:<5} {r['role']:<8} ERROR  {r['error']}")
            continue
        tools = ",".join(t["name"] for t in r["tools"]) or "—"
        mark = "đúng" if r["right"] else "SAI "
        lang = f" [ngôn ngữ: {', '.join(r['language'])}]" if r["language"] else ""
        head = f"{r['id']:<5} {r['role']:<8} {mark} {r['seconds']:>5}s"
        print(f"{head} {tools}{lang} {'; '.join(r['wrong'])}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


async def _main(args) -> None:
    spec = json.loads(Path(args.questions).read_text(encoding="utf-8"))
    questions = [q for q in spec["questions"] if not args.only or q["id"] in args.only]
    password = args.password or spec["password"]
    accounts = {role: args.email or email for role, email in spec["accounts"].items()}
    gate = asyncio.Semaphore(args.concurrency)
    async with httpx.AsyncClient(base_url=args.base_url, timeout=300) as client:
        sessions = _Sessions(client, accounts, password)
        for role in accounts:
            await sessions.get(role)  # a wrong password stops here, not per question

        async def one(question):
            async with gate:
                try:
                    session = await sessions.get(question["role"])
                    return await _ask(client, session, question)
                except Exception as error:
                    return {
                        "id": question["id"],
                        "role": question["role"],
                        "error": str(error)[:200],
                    }

        results = await asyncio.gather(*(one(q) for q in questions))
    summary = _report(results)
    out = Path(args.out or f"chat-eval-{datetime.now():%Y%m%d-%H%M%S}.json")
    out.write_text(
        json.dumps(
            {"summary": summary, "results": results}, ensure_ascii=False, indent=2
        ),
        encoding="utf-8",
    )
    print(f"written {out}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--questions", default=str(QUESTIONS))
    parser.add_argument("--only", nargs="*", help="ids of the questions to ask")
    parser.add_argument("--email", help="account for every role (default: the file's)")
    parser.add_argument("--password", help="its password (default: the file's)")
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--out", default=None, help="JSON report path")
    asyncio.run(_main(parser.parse_args()))


if __name__ == "__main__":
    main()
