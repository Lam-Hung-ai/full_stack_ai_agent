import { NextResponse, type NextRequest } from "next/server";
import { ACCESS_COOKIE } from "@/lib/auth/cookies";

/**
 * Sends a visitor with no session to the login page before the app renders, so
 * a signed-out user never sees the app shell. This is for the visitor's sake
 * only: the cookie's presence proves nothing (it may be expired or revoked, the
 * page then finds out through the API), and every API call is authorised by
 * FastAPI regardless.
 */
export function proxy(request: NextRequest) {
  if (request.cookies.has(ACCESS_COOKIE)) return NextResponse.next();

  const login = request.nextUrl.clone();
  const target = request.nextUrl.pathname + request.nextUrl.search;
  login.pathname = "/login";
  login.search = "";
  if (target !== "/") login.searchParams.set("next", target);
  return NextResponse.redirect(login);
}

// The pages that need a session: the `(app)` route group. Not the login and
// register pages, the public share links or the API.
export const config = {
  matcher: ["/", "/c/:path*", "/organizations/:path*", "/admin/:path*"],
};
