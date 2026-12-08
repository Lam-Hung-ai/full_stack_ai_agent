// A stand-in for FastAPI for browser tests. No database, only enough of the
// contract (docs/frontend-session-cookie-plan.md, modules/auth/router.py) for the
// pages to run:
//
// - a public share (what the Next server fetches itself, which `page.route`
//   cannot intercept);
// - the cookie session: login, session, refresh and logout set and rotate the
//   `access_token` and `refresh_token` cookies and, for a page that sends
//   `X-Session-Mode: cookie`, leave the token out of the JSON;
// - the few reads the app shell makes once signed in.
//
// `POST /__test/reset`, `POST /__test/expire` and `GET /__test/state` are for
// the tests: reset the state, make the current access token run out, read the
// counters.
import { createServer } from "node:http";

const port = Number(process.env.MOCK_BACKEND_PORT ?? 4010);
const PAGE_ORIGIN = "http://localhost:3100";
const EMAIL = "an@example.com";
const PASSWORD = "Str0ng!pass";

const share = {
  can_copy: false,
  current_turn_id: "t2",
  mode: "public",
  published_at: "2026-12-01T10:00:00Z",
  title: "Kế hoạch ra mắt sản phẩm",
  version: 3,
  turns: [
    {
      id: "t1",
      parent_turn_id: null,
      role: "user",
      status: "completed",
      sibling_ids: ["t1"],
      created_at: "2026-12-01T09:00:00Z",
      content: [{ id: "m1", role: "user", content: "Lập kế hoạch ra mắt" }],
    },
    {
      id: "t2",
      parent_turn_id: "t1",
      role: "assistant",
      status: "completed",
      sibling_ids: ["t2"],
      created_at: "2026-12-01T09:01:00Z",
      content: [{ id: "m2", role: "assistant", content: "Tuần một: chuẩn bị tài liệu" }],
    },
  ],
};

const user = {
  id: "11111111-1111-4111-8111-111111111111",
  name: "An",
  email: EMAIL,
  email_verified: true,
  is_superuser: false,
  avatar_url: null,
  created_at: "2026-12-01T00:00:00Z",
};
const workspaces = [
  { id: "22222222-2222-4222-8222-222222222222", kind: "personal", name: null, organization_id: null },
];
const conversation = (id) => ({
  id,
  title: "Kế hoạch tuần này",
  workspace_id: "22222222-2222-4222-8222-222222222222",
  folder_id: null,
  pinned_at: null,
  archived_at: null,
  current_turn_id: "h2",
  created_at: "2026-12-01T09:00:00Z",
  updated_at: "2026-12-01T09:05:00Z",
  active_assistant: null,
});
const history = {
  current_turn_id: "h2",
  data: [
    {
      id: "h1",
      parent_turn_id: null,
      role: "user",
      status: "completed",
      sibling_ids: ["h1"],
      created_at: "2026-12-01T09:00:00Z",
      updated_at: "2026-12-01T09:00:00Z",
      content: [{ id: "n1", role: "user", content: "Việc cần làm tuần này?" }],
    },
    {
      id: "h2",
      parent_turn_id: "h1",
      role: "assistant",
      status: "completed",
      sibling_ids: ["h2"],
      created_at: "2026-12-01T09:01:00Z",
      updated_at: "2026-12-01T09:05:00Z",
      content: [{ id: "n2", role: "assistant", content: "Gửi báo cáo cho khách hàng" }],
    },
  ],
};
const emptyPage = {
  data: [],
  pagination: {
    has_next_page: false,
    has_previous_page: false,
    page: 1,
    page_size: 20,
    total_items: 0,
    total_pages: 0,
  },
};

let state;
function reset() {
  state = {
    seq: 0,
    logins: 0,
    sessionCalls: 0,
    refreshCalls: 0,
    searchCalls: 0,
    conversationCalls: 0,
    historyCalls: 0,
    rejectedOrigins: 0,
    refreshToken: null,
    validAccess: new Set(),
  };
}
reset();

const cookiesOf = (request) =>
  Object.fromEntries(
    (request.headers.cookie ?? "")
      .split(";")
      .map((part) => part.trim().split("="))
      .filter(([name]) => name),
  );

// The cookies the backend sets for a browser session.
function sessionCookies() {
  const refresh = `refresh-${++state.seq}`;
  const access = `access-${++state.seq}`;
  state.refreshToken = refresh;
  state.validAccess.add(access);
  return {
    access,
    setCookie: [
      `access_token=${access}; Path=/; HttpOnly; SameSite=Lax`,
      `refresh_token=${refresh}; Path=/api/v1/auth; HttpOnly; SameSite=Strict`,
      `remember_login=0; Path=/api/v1/auth; HttpOnly; SameSite=Strict`,
    ],
  };
}

const clearCookies = [
  "access_token=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax",
  "refresh_token=; Path=/api/v1/auth; Max-Age=0; HttpOnly; SameSite=Strict",
  "remember_login=; Path=/api/v1/auth; Max-Age=0; HttpOnly; SameSite=Strict",
];

function readBody(request) {
  return new Promise((resolve) => {
    let text = "";
    request.on("data", (chunk) => (text += chunk));
    request.on("end", () => {
      try {
        resolve(text ? JSON.parse(text) : {});
      } catch {
        resolve({});
      }
    });
  });
}

createServer(async (request, response) => {
  const url = new URL(request.url ?? "/", "http://localhost");
  const path = url.pathname;
  const cookieMode = (request.headers["x-session-mode"] ?? "").toLowerCase() === "cookie";
  const send = (status, body, setCookie = []) => {
    const headers = { "Content-Type": "application/json" };
    if (setCookie.length) headers["Set-Cookie"] = setCookie;
    response.writeHead(status, headers);
    response.end(body === undefined ? undefined : JSON.stringify(body));
  };
  const error = (status, code) => send(status, { error: { code } });
  // Cookie endpoints that change state accept only our own page.
  const fromOurPage = () => {
    if (request.headers.origin === PAGE_ORIGIN) return true;
    state.rejectedOrigins += 1;
    error(403, "untrusted_origin");
    return false;
  };
  // The browser sends the access cookie; the Next server, rendering for the
  // signed-in user, sends the same token as a bearer header.
  const signedIn = () => {
    const bearer = (request.headers.authorization ?? "").replace(/^Bearer /, "");
    if (state.validAccess.has(bearer) || state.validAccess.has(cookiesOf(request).access_token)) {
      return true;
    }
    error(401, "invalid_access_token");
    return false;
  };
  const tokenBody = (access) => ({
    access_token: cookieMode ? null : access,
    token_type: "bearer",
    expires_in: 900,
  });

  if (path === "/__test/reset") return reset(), send(204);
  if (path === "/__test/expire") return state.validAccess.clear(), send(204);
  if (path === "/__test/state") {
    // The counters only: never the tokens.
    const { logins, sessionCalls, refreshCalls, searchCalls, conversationCalls, historyCalls } = state;
    return send(200, {
      logins,
      sessionCalls,
      refreshCalls,
      searchCalls,
      conversationCalls,
      historyCalls,
      rejectedOrigins: state.rejectedOrigins,
    });
  }

  // --- the session ----------------------------------------------------------
  if (path === "/api/v1/auth/login" && request.method === "POST") {
    const body = await readBody(request);
    if (body.email !== EMAIL || body.password !== PASSWORD) return error(401, "invalid_credentials");
    state.logins += 1;
    const { access, setCookie } = sessionCookies();
    return send(200, tokenBody(access), setCookie);
  }
  if (path === "/api/v1/auth/refresh" || path === "/api/v1/auth/session") {
    if (!fromOurPage()) return;
    if (!state.refreshToken || cookiesOf(request).refresh_token !== state.refreshToken) {
      return error(401, "invalid_refresh_token");
    }
    const { access, setCookie } = sessionCookies();
    if (path.endsWith("/refresh")) {
      state.refreshCalls += 1;
      return send(200, tokenBody(access), setCookie);
    }
    state.sessionCalls += 1;
    return send(200, { ...tokenBody(access), user, workspaces }, setCookie);
  }
  if (path === "/api/v1/auth/logout" && request.method === "POST") {
    if (!fromOurPage()) return;
    state.refreshToken = null;
    state.validAccess.clear();
    return send(204, undefined, clearCookies);
  }

  // --- what the signed-in app shell reads ----------------------------------------
  if (path === "/api/v1/users/me") return signedIn() && send(200, user);
  if (path === "/api/v1/workspaces") {
    return signedIn() && send(200, { ...emptyPage, data: workspaces });
  }
  if (/^\/api\/v1\/workspaces\/[^/]+\/conversations\/search$/.test(path)) {
    if (!signedIn()) return;
    state.searchCalls += 1;
    return send(200, emptyPage);
  }
  if (/^\/api\/v1\/workspaces\/[^/]+\/(conversations|folders)$/.test(path)) {
    return signedIn() && send(200, emptyPage);
  }

  if (/^\/api\/v1\/conversations\/[^/]+$/.test(path)) {
    if (!signedIn()) return;
    state.conversationCalls += 1;
    return send(200, conversation(path.split("/").pop()));
  }
  if (/^\/api\/v1\/conversations\/[^/]+\/turns$/.test(path)) {
    if (!signedIn()) return;
    state.historyCalls += 1;
    return send(200, history);
  }

  // --- a public share -------------------------------------------------------------
  if (path === "/api/v1/shares/public-link") return send(200, share);
  if (path.startsWith("/api/v1/shares/")) return error(404, "share_not_found");
  return error(404, "not_found");
}).listen(port, "127.0.0.1", () => console.log(`mock backend on ${port}`));
