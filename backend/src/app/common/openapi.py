"""Stable operation ids for the OpenAPI document.

The frontend generates its client and hooks from this document, and the names
of the generated functions come from `operationId`. FastAPI's default id is the
function name plus the path and method
(`send_turn_api_v1_conversations__id__turns_post`), which changes whenever a
path changes. This id is `<tag>_<function name>`
(`conversations_send_turn`), so it only changes when the endpoint is renamed or
moved to another tag, and every such change shows up in the generated client.
"""

import re

from fastapi.routing import APIRoute


def operation_id(route: APIRoute) -> str:
    tag = route.tags[0] if route.tags else "default"
    return f"{re.sub(r'[^a-z0-9]+', '_', str(tag).lower()).strip('_')}_{route.name}"
