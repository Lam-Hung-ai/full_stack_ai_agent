"""Only the public internet for the web tools (SSRF, S18, RR-20).

`read_web_page` fetches whatever address the model names, and that address
may come from another web page, so it refuses any that is not on the public
internet: the host must resolve only to global addresses, before the crawl
and again after its redirects.
"""

import asyncio
import ipaddress
import socket
from typing import Any
from urllib.parse import urlsplit

from app.modules.ai.tools.results import ToolError

NOT_PUBLIC = "Chỉ đọc được trang công khai trên Internet (http, https)."


def is_web_url(value: Any) -> bool:
    return isinstance(value, str) and urlsplit(value).scheme in {"http", "https"}


async def _addresses(host: str, port: int) -> list[str]:
    """Every address `host` resolves to (tests replace it)."""
    infos = await asyncio.get_running_loop().getaddrinfo(
        host, port, type=socket.SOCK_STREAM
    )
    return [str(info[4][0]) for info in infos]


async def require_public(url: str) -> None:
    """Refuse an address that is not on the public internet: another scheme,
    a host name that does not resolve, or one that resolves to a private,
    loopback, link-local or reserved address (the compose services, the
    office network, cloud metadata)."""
    parts = urlsplit(url.strip())
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise ToolError(NOT_PUBLIC)
    try:
        port = parts.port or (443 if parts.scheme == "https" else 80)
        addresses = (
            [parts.hostname]
            if _is_ip(parts.hostname)
            else await _addresses(parts.hostname, port)
        )
    except (OSError, ValueError) as error:
        raise ToolError("Không tìm thấy máy chủ của địa chỉ này.") from error
    if not addresses or not all(_is_public(address) for address in addresses):
        raise ToolError(NOT_PUBLIC)


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def _is_public(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast
