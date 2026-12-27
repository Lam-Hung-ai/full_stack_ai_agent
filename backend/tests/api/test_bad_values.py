"""A value PostgreSQL cannot hold is the caller's mistake: 422, never 500."""

import pytest

BEYOND_BIGINT = 10**18


@pytest.fixture
async def signed_in(make_user, login):
    user = make_user("an@example.com")
    return await login(user), user.personal_workspace_id


async def test_a_page_beyond_bigint(client, signed_in):
    headers, _ = signed_in
    response = await client.get(
        "/api/v1/workspaces", params={"page": BEYOND_BIGINT}, headers=headers
    )
    assert response.status_code == 422, response.text


async def test_a_nul_character_in_a_search(client, signed_in):
    headers, workspace = signed_in
    response = await client.get(
        f"/api/v1/workspaces/{workspace}/conversations/search",
        params={"q": "ab\x00c"},
        headers=headers,
    )
    assert response.status_code == 422, response.text


async def test_a_nul_character_in_a_title(client, signed_in):
    headers, workspace = signed_in
    response = await client.post(
        f"/api/v1/workspaces/{workspace}/conversations",
        json={"title": "a\x00b"},
        headers=headers,
    )
    assert response.status_code == 422, response.text
