"""Cross-site request forgery defence for requests authenticated by a cookie.

A browser attaches cookies to a request whoever started it, so an endpoint that
trusts a cookie must refuse requests that did not come from our own pages.
Bearer-authenticated clients (scripts, tests) are not affected: a page on
another site cannot make the browser add that header.

The rule, applied to every method that changes state:

* `Sec-Fetch-Site`, when the browser sends it, must be `same-origin`. `same-site`
  (a sibling subdomain) and `cross-site` are refused, and so is `none`.
* `Origin`, when sent, must be one of `allowed_origins`, compared as a whole
  string, and `Origin: null` is refused.
* A request that carries neither header is refused: browsers always send
  `Origin` on a POST, PUT, PATCH or DELETE, so its absence means the request
  was not made by a page.
"""

from fastapi import Request

from app.common.exceptions.handlers import fail
from app.config.settings import get_settings


def require_same_origin(request: Request) -> None:
    fetch_site = request.headers.get("sec-fetch-site")
    origin = request.headers.get("origin")
    if fetch_site is not None and fetch_site != "same-origin":
        fail(403, "untrusted_origin")
    if origin is not None:
        if origin not in get_settings().allowed_origins:
            fail(403, "untrusted_origin")
    elif fetch_site is None:
        fail(403, "untrusted_origin")
