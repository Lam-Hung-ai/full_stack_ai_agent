"""The OpenAPI document is the contract the frontend generates its client from."""

import re

OPERATION_ID = re.compile(r"^[a-z0-9]+(_[a-z0-9]+)+$")


async def spec(client) -> dict:
    response = await client.get("/openapi.json")
    assert response.status_code == 200
    return response.json()


async def test_operation_ids_are_unique_and_do_not_embed_the_path(client):
    document = await spec(client)
    ids = [
        operation["operationId"]
        for item in document["paths"].values()
        for operation in item.values()
    ]
    assert len(ids) > 50
    assert len(ids) == len(set(ids)), "two operations share an operationId"
    for operation_id in ids:
        assert OPERATION_ID.match(operation_id), operation_id
        # FastAPI's default id ends with the path and the method.
        assert "_api_v1_" not in operation_id, operation_id


async def test_operation_ids_follow_tag_and_function_name(client):
    """These names become the generated hooks; changing one is a breaking change
    for the frontend, so it has to be done on purpose."""
    document = await spec(client)
    by_route = {
        (method, path): operation["operationId"]
        for path, item in document["paths"].items()
        for method, operation in item.items()
    }
    assert by_route[("post", "/api/v1/auth/login")] == "authentication_login"
    assert by_route[("post", "/api/v1/auth/refresh")] == "authentication_refresh"
    assert by_route[("get", "/health")] == "health_health"


async def test_the_file_download_keeps_its_name_after_moving_to_conversations(client):
    """The route lives in the conversations module but keeps the `Files` tag,
    so the generated function stays `filesDownloadFile` (module boundaries)."""
    document = await spec(client)
    path = "/api/v1/conversations/{conversation_id}/files/{file_id}"
    operation = document["paths"][path]["get"]
    assert operation["operationId"] == "files_download_file"
    assert operation["tags"][0] == "Files"
