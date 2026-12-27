"""`search_web`, `read_web_page` (S18, after hr-ai): SearXNG and crawl4ai behind an
`httpx.MockTransport`, the host names behind a fake resolver; a turn runs the
tools as it would against the compose services. Tavily and Exa stand in for a
provider that cannot answer; their SDK clients are replaced by fakes."""

import json
from typing import Any

import httpx
import pytest
from exa_py.errors import ExaTimeoutError
from pydantic import SecretStr, ValidationError
from tavily.errors import (
    BadRequestError,
    ForbiddenError,
    InvalidAPIKeyError,
    UsageLimitExceededError,
)

from app.config.settings import get_settings
from app.modules.ai.tools import public_url, web
from app.modules.ai.tools.results import ToolError

WEB_TOOLS = {"search_web", "read_web_page"}
TOKEN = "crawl-token"

#: Host names the fake resolver knows; anything else does not resolve.
DNS = {
    "example.com": ["93.184.215.14"],
    "localhost": ["127.0.0.1", "::1"],
    "news.example.com": ["93.184.215.15", "2606:2800:21f:cb07::1"],
    "intranet.example.com": ["10.254.40.96"],
    "mixed.example.com": ["93.184.215.16", "192.168.1.10"],
    "mapped.example.com": ["::ffff:127.0.0.1"],
    "unreadable.example.com": ["93.184.215.17", "not-an-address"],
}


def page(url: str, **result: Any) -> dict[str, Any]:
    """A crawl4ai `/crawl` answer for one page."""
    return {
        "success": True,
        "results": [
            {
                "url": url,
                "success": True,
                "status_code": 200,
                "redirected_url": url,
                "error_message": "",
                "metadata": {"title": "Báo cáo lương IT 2026"},
                "markdown": {
                    "raw_markdown": "toàn bộ trang",
                    "fit_markdown": "# Lương\n\n\n\nXem [bảng lương](https://"
                    "example.com/b) và ![biểu đồ](https://example.com/c.png)ở trên.",
                },
                **result,
            }
        ],
    }


@pytest.fixture
async def tenant(make_user, login) -> dict[str, Any]:
    """A user in a personal workspace, which holds every tool grant."""
    user = make_user("owner@example.com")
    return {"user": user, "headers": await login(user)}


@pytest.fixture
def call_tool(call_tool, tenant):
    """The shared fixture, for the tenant's user."""

    async def call(name: str, args: dict[str, Any], *, headers: dict[str, str]):
        return await call_tool(name, args, user=tenant["user"], headers=headers)

    return call


@pytest.fixture
def offered_tools(offered_tools, tenant):
    async def offered(headers: dict[str, str]) -> frozenset[str]:
        return await offered_tools(tenant["user"], headers)

    return offered


@pytest.fixture(autouse=True)
def only_what_a_test_configures(monkeypatch):
    """No provider is configured (whatever the dev machine's .env says) and
    none is resting until a test says so."""
    settings = get_settings()
    monkeypatch.setattr(settings, "searxng_url", None)
    monkeypatch.setattr(settings, "crawl4ai_url", None)
    monkeypatch.setattr(settings, "crawl4ai_api_token", None)
    monkeypatch.setattr(settings, "tavily_api_key", None)
    monkeypatch.setattr(settings, "exa_api_key", None)
    monkeypatch.setattr(settings, "web_search_providers", ["searxng", "tavily", "exa"])
    monkeypatch.setattr(settings, "web_read_providers", ["crawl4ai", "tavily", "exa"])
    monkeypatch.setattr(web, "_resting", {})


class Services:
    """What the fake SearXNG and crawl4ai answer, and what they were asked."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.search: httpx.Response = httpx.Response(200, json={"results": []})
        self.crawl: httpx.Response = httpx.Response(
            200, json=page("https://example.com/")
        )

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.search if request.url.host == "searxng" else self.crawl

    @property
    def crawled(self) -> list[dict[str, Any]]:
        return [
            json.loads(r.content) for r in self.requests if r.url.host == "crawl4ai"
        ]


@pytest.fixture
def services(monkeypatch) -> Services:
    fake = Services()
    settings = get_settings()
    monkeypatch.setattr(settings, "searxng_url", "http://searxng:8080")
    monkeypatch.setattr(settings, "crawl4ai_url", "http://crawl4ai:11235")
    monkeypatch.setattr(settings, "crawl4ai_api_token", SecretStr(TOKEN))
    monkeypatch.setattr(web, "_transport", httpx.MockTransport(fake))

    async def resolve(host: str, _port: int) -> list[str]:
        if host not in DNS:
            raise OSError("name does not resolve")
        return DNS[host]

    monkeypatch.setattr(public_url, "_addresses", resolve)
    return fake


# --- offering --------------------------------------------------------------------


async def test_a_personal_workspace_gets_the_web_tools_once_configured(
    client, tenant, services, offered_tools
):
    # They read no data of the app, so they need only their own grant.
    assert WEB_TOOLS <= await offered_tools(tenant["headers"])


async def test_a_tool_whose_service_is_not_configured_is_neither_offered_nor_run(
    client, tenant, services, offered_tools, call_tool, monkeypatch
):
    monkeypatch.setattr(get_settings(), "crawl4ai_url", None)

    tools = await offered_tools(tenant["headers"])

    assert "search_web" in tools
    assert "read_web_page" not in tools
    with pytest.raises(ToolError):
        await call_tool(
            "read_web_page", {"url": "https://example.com/"}, headers=tenant["headers"]
        )
    assert services.crawled == []


# --- search_web ------------------------------------------------------------------


async def test_search_gives_the_first_results_in_short(
    client, tenant, services, call_tool
):
    rows = [
        {
            "url": f"https://news.example.com/{n}",
            "title": f"Lương IT {n}",
            "content": "Mức lương " + "rất " * 200 + "cao",
            "engine": "duckduckgo",
            "publishedDate": "2026-10-30T00:00:00" if n == 0 else None,
            "score": 2.0,
        }
        for n in range(10)
    ]
    rows.insert(1, {"url": "magnet:?xt=urn:btih:abc", "title": "Không phải trang web"})
    services.search = httpx.Response(200, json={"results": rows})

    result = await call_tool(
        "search_web",
        {"query": " lương IT Hà Nội ", "time_range": "month"},
        headers=tenant["headers"],
    )

    assert result["query"] == "lương IT Hà Nội"
    assert (result["total"], result["shown"]) == (10, web.SEARCH_LIMIT)
    first = result["items"][0]
    assert set(first) == {"title", "url", "snippet", "source", "published"}
    assert first["url"] == "https://news.example.com/0"
    assert first["source"] == "news.example.com"
    assert first["published"] == "2026-10-30T00:00:00"
    assert len(first["snippet"]) <= web.SNIPPET_CHARS and first["snippet"].endswith("…")
    (request,) = services.requests
    assert request.url.path == "/search"
    assert dict(request.url.params) == {
        "q": "lương IT Hà Nội",
        "format": "json",
        "safesearch": "0",
        "time_range": "month",
    }


@pytest.mark.parametrize(
    "answer",
    [
        httpx.Response(403, text="Forbidden"),
        httpx.Response(200, text="<html>not json</html>"),
    ],
)
async def test_a_search_that_fails_is_an_error_step(
    client, tenant, services, call_tool, answer
):
    services.search = answer

    with pytest.raises(ToolError, match="Không tìm kiếm được"):
        await call_tool("search_web", {"query": "lương"}, headers=tenant["headers"])


# --- read_web_page ---------------------------------------------------------------


async def test_a_page_comes_back_as_text_without_link_addresses(
    client, tenant, services, call_tool
):
    result = await call_tool(
        "read_web_page", {"url": "https://example.com/"}, headers=tenant["headers"]
    )

    assert result == {
        "url": "https://example.com/",
        "source": "example.com",
        "title": "Báo cáo lương IT 2026",
        "content": "# Lương\n\nXem bảng lương và ở trên.",
        "truncated": False,
        "provider": "crawl4ai",
    }
    (request,) = services.requests
    assert request.url.path == "/crawl"
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    (body,) = services.crawled
    assert body["urls"] == ["https://example.com/"]
    generator = body["crawler_config"]["params"]["markdown_generator"]["params"]
    assert generator["content_filter"]["type"] == "PruningContentFilter"


async def test_a_query_keeps_only_the_passages_about_it_and_long_pages_are_cut(
    client, tenant, services, call_tool
):
    services.crawl = httpx.Response(
        200,
        json=page(
            "https://example.com/luat",
            markdown={"raw_markdown": "chữ " * 10_000, "fit_markdown": ""},
        ),
    )

    result = await call_tool(
        "read_web_page",
        {"url": "https://example.com/luat", "query": "thời gian thử việc"},
        headers=tenant["headers"],
    )

    assert result["truncated"] is True
    assert len(result["content"]) == web.PAGE_CHARS
    (body,) = services.crawled
    content_filter = body["crawler_config"]["params"]["markdown_generator"]["params"][
        "content_filter"
    ]
    assert content_filter["type"] == "BM25ContentFilter"
    assert content_filter["params"]["user_query"] == "thời gian thử việc"


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:8000/api/v1/health",
        "http://127.0.0.1/",
        "http://10.0.0.5/",
        "http://169.254.169.254/latest/meta-data",
        "http://[::1]/",
        "http://intranet.example.com/",
        "http://mixed.example.com/",
        "http://mapped.example.com/",
        "http://unreadable.example.com/",
        "file:///etc/passwd",
        "ftp://example.com/a",
        "example.com",
        # Chromium reads "\\" as "/": the host it fetches is the first one.
        "http://169.254.169.254\\@example.com/",
        "http://user@example.com/",
        "http://example.com/\tx",
    ],
)
async def test_an_address_off_the_public_internet_is_never_crawled(
    client, tenant, services, call_tool, url
):
    with pytest.raises(ToolError, match="trang công khai"):
        await call_tool("read_web_page", {"url": url}, headers=tenant["headers"])

    assert services.crawled == []


async def test_a_host_that_does_not_resolve_is_said_so(
    client, tenant, services, call_tool
):
    with pytest.raises(ToolError, match="Không tìm thấy máy chủ"):
        await call_tool(
            "read_web_page",
            {"url": "http://nowhere.invalid/"},
            headers=tenant["headers"],
        )
    assert services.crawled == []


async def test_a_redirect_to_a_private_address_hides_the_page(
    client, tenant, services, call_tool
):
    services.crawl = httpx.Response(
        200,
        json=page(
            "https://example.com/r",
            redirected_url="http://intranet.example.com/admin",
            metadata={"title": "Trang nội bộ"},
        ),
    )

    with pytest.raises(ToolError, match="trang công khai") as refused:
        await call_tool(
            "read_web_page", {"url": "https://example.com/r"}, headers=tenant["headers"]
        )

    assert "Trang nội bộ" not in str(refused.value)


@pytest.mark.parametrize(
    ("answer", "message"),
    [
        # crawl4ai answers 500 without the reason when a page fails to load.
        (
            httpx.Response(500, json={"error": "Internal server error"}),
            "chặn trình đọc tự động",
        ),
        (
            httpx.Response(200, json=page("https://example.com/", success=False)),
            "Thử trang khác",
        ),
        (
            httpx.Response(200, json=page("https://example.com/", status_code=404)),
            "HTTP 404",
        ),
        (
            httpx.Response(
                200, json=page("https://example.com/", markdown={"raw_markdown": "  "})
            ),
            "không có nội dung chữ",
        ),
        (
            httpx.Response(401, json={"detail": "Authentication required"}),
            "Thử lại sau",
        ),
    ],
)
async def test_a_page_that_cannot_be_read_is_an_error_step(
    client, tenant, services, call_tool, answer, message
):
    services.crawl = answer

    with pytest.raises(ToolError, match=message):
        await call_tool(
            "read_web_page", {"url": "https://example.com/"}, headers=tenant["headers"]
        )


# --- one search provider stands in for another ------------------------------------


def a_result(n: int = 1) -> dict[str, Any]:
    return web.result(f"https://www.site{n}.vn/a", f"Trang {n}", "Nội dung")


@pytest.fixture
def fake_providers(monkeypatch):
    """Replace the providers' searches: each answers with rows or raises.
    Returns the queries each one got."""
    calls: dict[str, list[tuple[str, Any]]] = {name: [] for name in web.PROVIDERS}

    def install(**behaviour: Any) -> dict[str, list[tuple[str, Any]]]:
        for name, outcome in behaviour.items():

            async def search(query, time_range, name=name, outcome=outcome):
                calls[name].append((query, time_range))
                if isinstance(outcome, Exception):
                    raise outcome
                return outcome

            monkeypatch.setitem(
                web.PROVIDERS, name, web.Provider(name, lambda: True, search)
            )
        return calls

    return install


async def test_without_any_provider_search_web_is_not_offered(
    client, tenant, offered_tools, call_tool
):
    assert "search_web" not in await offered_tools(tenant["headers"])
    with pytest.raises(ToolError):
        await call_tool("search_web", {"query": "lương"}, headers=tenant["headers"])


async def test_a_spent_provider_gives_way_and_rests(
    client, tenant, fake_providers, call_tool
):
    calls = fake_providers(
        searxng=web.Unavailable("down"),
        tavily=web.Unavailable("quota", web.SPENT_REST),
        exa=[a_result()],
    )

    first = await call_tool(
        "search_web", {"query": "luật lao động"}, headers=tenant["headers"]
    )
    second = await call_tool(
        "search_web",
        {"query": "thử việc", "time_range": "year"},
        headers=tenant["headers"],
    )

    assert first["provider"] == second["provider"] == "exa"
    assert second["items"] == [a_result()]
    # SearXNG failed without a rest and is asked again; Tavily rests.
    assert len(calls["searxng"]) == 2
    assert len(calls["tavily"]) == 1
    assert calls["exa"][-1] == ("thử việc", "year")


async def test_a_provider_that_finds_nothing_gives_way(fake_providers):
    fake_providers(searxng=[], tavily=[a_result(2)], exa=[a_result(3)])

    result = await web.search_web.ainvoke({"query": "a"})

    assert result["provider"] == "tavily"
    assert (result["total"], result["shown"]) == (1, 1)


@pytest.mark.parametrize("written", ["none", "None", "all", ""])
async def test_a_time_range_meaning_no_limit_searches_all_time(fake_providers, written):
    calls = fake_providers(searxng=[a_result(1)])

    result = await web.search_web.ainvoke({"query": "a", "time_range": written})

    assert result["total"] == 1
    assert calls["searxng"] == [("a", None)]


async def test_a_wrong_time_range_is_still_refused(fake_providers):
    fake_providers(searxng=[a_result(1)])

    with pytest.raises(ValidationError):
        await web.search_web.ainvoke({"query": "a", "time_range": "decade"})


async def test_nothing_found_anywhere_is_an_empty_result(fake_providers):
    fake_providers(searxng=[], tavily=web.Unavailable("down"), exa=[])

    result = await web.search_web.ainvoke({"query": "a"})

    assert (result["items"], result["total"]) == ([], 0)


async def test_when_every_provider_fails_the_model_is_told(fake_providers):
    fake_providers(
        searxng=web.Unavailable("down"),
        tavily=web.Unavailable("quota", web.SPENT_REST),
        exa=web.Unavailable("quota", web.SPENT_REST),
    )

    with pytest.raises(ToolError, match="hết lượt tìm miễn phí"):
        await web.search_web.ainvoke({"query": "a"})


async def test_resting_providers_are_still_asked_when_all_rest(fake_providers):
    calls = fake_providers(searxng=[a_result()], tavily=[a_result()], exa=[])
    web._resting.update(searxng=float("inf"), tavily=float("inf"))

    result = await web.search_web.ainvoke({"query": "a"})

    assert result["provider"] == "searxng"
    assert calls["searxng"] and not calls["tavily"]
    assert "searxng" not in web._resting


def test_providers_follow_the_configured_order_and_need_their_setting(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "searxng_url", None)
    monkeypatch.setattr(settings, "tavily_api_key", SecretStr("t"))
    monkeypatch.setattr(settings, "exa_api_key", SecretStr("e"))
    monkeypatch.setattr(settings, "web_search_providers", ["exa", "tavily", "searxng"])

    assert [provider.name for provider in web.providers()] == ["exa", "tavily"]
    monkeypatch.setattr(settings, "exa_api_key", None)
    assert [provider.name for provider in web.providers()] == ["tavily"]
    assert web.search_configured()


async def test_searxng_rate_limited_rests_briefly(client, tenant, services, call_tool):
    services.search = httpx.Response(429, text="Too Many Requests")

    with pytest.raises(ToolError):
        await call_tool("search_web", {"query": "a"}, headers=tenant["headers"])

    assert web._resting["searxng"] > 0


# --- Tavily ------------------------------------------------------------------------


class FakeTavily:
    outcome: Any = None
    kwargs: dict[str, Any] = {}

    def __init__(self, api_key: str) -> None:
        FakeTavily.kwargs = {"api_key": api_key}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return None

    async def search(self, query: str, **kwargs: Any):
        FakeTavily.kwargs |= {"query": query, **kwargs}
        if isinstance(FakeTavily.outcome, Exception):
            raise FakeTavily.outcome
        return FakeTavily.outcome

    async def extract(self, urls: str, **kwargs: Any):
        FakeTavily.kwargs |= {"urls": urls, **kwargs}
        if isinstance(FakeTavily.outcome, Exception):
            raise FakeTavily.outcome
        return FakeTavily.outcome


@pytest.fixture
def tavily(monkeypatch):
    monkeypatch.setattr(get_settings(), "tavily_api_key", SecretStr("tvly-key"))
    monkeypatch.setattr(web, "AsyncTavilyClient", FakeTavily)
    return FakeTavily


async def test_tavily_searches_basic_in_vietnam(tavily):
    tavily.outcome = {
        "results": [
            {
                "title": "A",
                "url": "https://a.vn/1",
                "content": "x",
                "published_date": "Tue, 21 May 2024",
            },
            {"title": "No url", "url": "", "content": "y"},
        ]
    }

    rows = await web._tavily("lương", "month")

    assert rows == [web.result("https://a.vn/1", "A", "x")]
    assert tavily.kwargs == {
        "api_key": "tvly-key",
        "query": "lương",
        "search_depth": "basic",
        "max_results": web.SEARCH_LIMIT,
        "time_range": "month",
        "country": "vietnam",
        "timeout": get_settings().web_tool_timeout_seconds,
    }


@pytest.mark.parametrize(
    ("error", "rest"),
    [
        (UsageLimitExceededError("429"), web.LIMITED_REST),
        (ForbiddenError("432 plan limit"), web.SPENT_REST),
        (InvalidAPIKeyError("401"), web.SPENT_REST),
        (BadRequestError("400"), 0.0),
        (httpx.ConnectError("down"), 0.0),
        # A 200 whose body is a proxy's HTML page; another 2xx.
        (json.JSONDecodeError("Expecting value", "<html>", 0), 0.0),
        (TypeError("exceptions must derive from BaseException"), 0.0),
    ],
)
async def test_tavily_errors_make_it_unavailable(tavily, error, rest):
    tavily.outcome = error
    with pytest.raises(web.Unavailable) as raised:
        await web._tavily("q", None)
    assert raised.value.rest == rest


# --- Exa ---------------------------------------------------------------------------


class FakeResult:
    def __init__(self, url: str, highlights: list[str] | None) -> None:
        self.url = url
        self.title = "Exa page"
        self.highlights = highlights
        self.published_date = "2026-09-30T00:00:00.000Z"


class FakeExa:
    outcome: Any = None
    kwargs: dict[str, Any] = {}

    def __init__(self, api_key: str, timeout: float) -> None:
        self.api_key = api_key

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return None

    async def search(self, query: str, **kwargs: Any):
        FakeExa.kwargs = {"query": query, **kwargs}
        if isinstance(FakeExa.outcome, Exception):
            raise FakeExa.outcome
        return FakeExa.outcome

    async def get_contents(self, urls: list[str], **kwargs: Any):
        FakeExa.kwargs = {"urls": urls, **kwargs}
        if isinstance(FakeExa.outcome, Exception):
            raise FakeExa.outcome
        return FakeExa.outcome


@pytest.fixture
def exa(monkeypatch):
    monkeypatch.setattr(get_settings(), "exa_api_key", SecretStr("exa-key"))
    monkeypatch.setattr(web, "AsyncExa", FakeExa)
    return FakeExa


async def test_exa_searches_pages_never_people(exa):
    class Response:
        results = [FakeResult("https://b.vn/2", ["câu một", "câu hai"])]

    exa.outcome = Response()

    (row,) = await web._exa("luật lao động", "week")

    assert row["snippet"] == "câu một câu hai"
    assert row["published"] == "2026-09-30T00:00:00.000Z"
    assert "category" not in exa.kwargs
    assert exa.kwargs["type"] == "auto"
    assert exa.kwargs["user_location"] == "VN"
    assert exa.kwargs["contents"] == {"highlights": True}
    assert exa.kwargs["start_published_date"] is not None


@pytest.mark.parametrize(
    ("error", "rest"),
    [
        (ValueError("Request failed with status code 429: slow"), web.LIMITED_REST),
        (ValueError("Request failed with status code 402: credits"), web.SPENT_REST),
        (ValueError("Request failed with status code 401: key"), web.SPENT_REST),
        (ValueError("Request failed with status code 500: boom"), 0.0),
        (ExaTimeoutError("slow"), 0.0),
        (httpx.ConnectError("down"), 0.0),
    ],
)
async def test_exa_errors_make_it_unavailable(exa, error, rest):
    exa.outcome = error
    with pytest.raises(web.Unavailable) as raised:
        await web._exa("q", None)
    assert raised.value.rest == rest


# --- one page reader stands in for another ----------------------------------------


async def test_a_page_crawl4ai_cannot_read_is_read_by_tavily(
    client, tenant, services, tavily, call_tool
):
    services.crawl = httpx.Response(500, json={"error": "Internal server error"})
    tavily.outcome = {
        "results": [
            {
                "url": "https://example.com/",
                "title": "Luật lao động",
                "raw_content": "Điều 25. [Thời gian](https://example.com/x) thử việc",
            }
        ],
        "failed_results": [],
    }

    result = await call_tool(
        "read_web_page",
        {"url": "https://example.com/", "query": "thử việc"},
        headers=tenant["headers"],
    )

    assert result == {
        "url": "https://example.com/",
        "source": "example.com",
        "title": "Luật lao động",
        "content": "Điều 25. Thời gian thử việc",
        "truncated": False,
        "provider": "tavily",
    }
    assert len(services.crawled) == 1
    assert tavily.kwargs == {
        "api_key": "tvly-key",
        "urls": "https://example.com/",
        "extract_depth": "basic",
        "format": "markdown",
        "query": "thử việc",
        "chunks_per_source": 5,
        "timeout": min(get_settings().web_tool_timeout_seconds, 60),
    }


async def test_a_page_behind_a_sign_in_wall_is_read_by_the_next_reader(
    client, tenant, services, tavily, call_tool
):
    # LinkedIn sends a browser without a session to /authwall, a sign-in form
    # crawl4ai reads without error; Tavily reads the profile itself.
    profile = "https://example.com/in/nguyen-van-a"
    services.crawl = httpx.Response(
        200,
        json=page(profile, redirected_url="https://example.com/authwall?trk=bf"),
    )
    tavily.outcome = {
        "results": [{"url": profile, "title": "A", "raw_content": "Backend"}],
        "failed_results": [],
    }

    result = await call_tool(
        "read_web_page", {"url": profile}, headers=tenant["headers"]
    )

    assert (result["provider"], result["url"], result["content"]) == (
        "tavily",
        profile,
        "Backend",
    )


async def test_a_sign_in_wall_no_reader_gets_past_is_said_so(
    client, tenant, services, call_tool
):
    services.crawl = httpx.Response(
        200,
        json=page(
            "https://example.com/in/a", redirected_url="https://example.com/login"
        ),
    )

    with pytest.raises(ToolError, match="yêu cầu đăng nhập"):
        await call_tool(
            "read_web_page",
            {"url": "https://example.com/in/a"},
            headers=tenant["headers"],
        )


async def test_without_crawl4ai_a_hosted_reader_is_enough(
    client, tenant, offered_tools, monkeypatch
):
    monkeypatch.setattr(get_settings(), "exa_api_key", SecretStr("e"))
    assert "read_web_page" in await offered_tools(tenant["headers"])


async def test_when_no_reader_can_read_the_page_says_why(
    client, tenant, services, tavily, exa, call_tool
):
    services.crawl = httpx.Response(401, json={"detail": "Authentication required"})
    tavily.outcome = {"results": [], "failed_results": [{"url": "x", "error": "no"}]}

    class Missing:
        results: list[Any] = []
        statuses = [FakeStatus("error", 404)]

    exa.outcome = Missing()

    # crawl4ai's own failure says nothing of the page; Tavily's does.
    with pytest.raises(ToolError, match="chặn trình đọc tự động"):
        await call_tool(
            "read_web_page", {"url": "https://example.com/"}, headers=tenant["headers"]
        )


async def test_a_spent_reader_rests_for_reading_and_searching(tavily, monkeypatch):
    monkeypatch.setattr(get_settings(), "crawl4ai_url", None)
    tavily.outcome = ForbiddenError("432 plan limit")

    with pytest.raises(ToolError):
        await web.read_web_page.ainvoke({"url": "https://93.184.215.14/"})

    assert web._resting["tavily"] > 0


async def test_a_redirect_to_a_private_address_stops_every_reader(
    client, tenant, services, tavily, call_tool
):
    tavily.kwargs = {}
    services.crawl = httpx.Response(
        200,
        json=page("https://example.com/r", redirected_url="http://10.0.0.5/admin"),
    )

    with pytest.raises(ToolError, match="trang công khai"):
        await call_tool(
            "read_web_page", {"url": "https://example.com/r"}, headers=tenant["headers"]
        )
    assert tavily.kwargs == {}


class FakeStatus:
    def __init__(self, status: str, code: int | None = None) -> None:
        self.status = status
        self.error = type("Error", (), {"http_status_code": code})() if code else None


class FakePage:
    url = "https://b.vn/luat"
    title = "Luật"
    text = "Toàn bộ trang"
    highlights = ["Đoạn một", "Đoạn hai"]


async def test_exa_reads_the_passages_about_the_query(exa):
    class Response:
        results = [FakePage()]
        statuses = [FakeStatus("success")]

    exa.outcome = Response()

    page = await web._exa_contents("https://b.vn/luat", "thử việc")
    whole = await web._exa_contents("https://b.vn/luat", None)

    assert page == {
        "url": "https://b.vn/luat",
        "title": "Luật",
        "text": "Đoạn một\n\nĐoạn hai",
    }
    assert whole["text"] == "Toàn bộ trang"
    assert exa.kwargs == {
        "urls": ["https://b.vn/luat"],
        "text": {"max_characters": web.PAGE_CHARS + 1},
    }


async def test_exa_says_the_page_answered_an_error(exa):
    class Response:
        results: list[Any] = []
        statuses = [FakeStatus("error", 404)]

    exa.outcome = Response()

    with pytest.raises(web.Unavailable) as raised:
        await web._exa_contents("https://b.vn/x", None)
    assert raised.value.message == "Trang trả lỗi HTTP 404."
    assert raised.value.rest == 0.0


async def test_tavily_extract_errors_make_it_unavailable(tavily):
    tavily.outcome = UsageLimitExceededError("429")
    with pytest.raises(web.Unavailable) as raised:
        await web._tavily_extract("https://a.vn", None)
    assert raised.value.rest == web.LIMITED_REST
