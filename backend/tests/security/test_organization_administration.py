"""Who may administer an organization (QD-24, QD-25): every endpoint asks for
its permission, and a permission never grows into more than its holder has."""

from uuid import uuid4

ORGS = "/api/v1/organizations"
INVITATIONS = "/api/v1/invitations"


async def roles_of(client, organization_id, headers):
    response = await client.get(f"{ORGS}/{organization_id}/roles", headers=headers)
    return {r["role_key"] or r["name"]: r for r in response.json()["data"]}


async def test_a_plain_member_administers_nothing(
    client, make_user, make_organization, add_member, assign_role, login, mailbox
):
    owner = make_user("owner@example.com")
    member = make_user("member@example.com")
    other = make_user("other@example.com")
    organization_id, _ = make_organization(owner)
    member_id = add_member(organization_id, member)
    other_id = add_member(organization_id, other)
    assign_role(organization_id, member_id, "member")
    assign_role(organization_id, other_id, "member")
    owner_headers = await login(owner)
    url = f"{ORGS}/{organization_id}"
    custom = await client.post(
        f"{url}/roles", json={"name": "Tạm"}, headers=owner_headers
    )
    role = custom.json()["id"]
    invited = await client.post(
        f"{url}/invitations", json={"email": "b@example.com"}, headers=owner_headers
    )
    invitation = invited.json()["id"]
    plain = (await roles_of(client, organization_id, owner_headers))["member"]["id"]

    attempts = {
        "rename": ("PATCH", "", {"name": "Của tôi"}),
        "list members": ("GET", "/members", None),
        "change roles": ("PATCH", f"/members/{member_id}", {"role_ids": [plain]}),
        "remove a member": ("DELETE", f"/members/{other_id}", None),
        "invite": ("POST", "/invitations", {"email": "c@example.com"}),
        "list invitations": ("GET", "/invitations", None),
        "revoke an invitation": ("DELETE", f"/invitations/{invitation}", None),
        "list roles": ("GET", "/roles", None),
        "create a role": ("POST", "/roles", {"name": "Mới"}),
        "change a role": ("PATCH", f"/roles/{role}", {"name": "Khác"}),
        "delete a role": ("DELETE", f"/roles/{role}", None),
    }
    headers = await login(member)
    refused = {}
    for name, (method, path, payload) in attempts.items():
        response = await client.request(
            method, url + path, json=payload, headers=headers
        )
        code = response.json()["error"]["code"] if response.content else None
        refused[name] = (response.status_code, code)
    assert refused == dict.fromkeys(attempts, (403, "permission_denied"))


async def test_nobody_assigns_a_role_beyond_their_own_rights(
    client, make_user, make_organization, add_member, assign_role, login
):
    """A role manager could otherwise promote anyone, themselves included."""
    owner = make_user("owner@example.com")
    manager = make_user("manager@example.com")
    organization_id, _ = make_organization(owner)
    manager_id = add_member(organization_id, manager)
    assign_role(organization_id, manager_id, "admin")
    owner_headers = await login(owner)
    url = f"{ORGS}/{organization_id}"
    roles = await roles_of(client, organization_id, owner_headers)
    weaker = [p for p in roles["admin"]["permissions"] if not p.startswith("tool.")]
    await client.patch(
        f"{url}/roles/{roles['admin']['id']}",
        json={"permissions": weaker},
        headers=owner_headers,
    )
    strong = await client.post(
        f"{url}/roles",
        json={"name": "Có tool", "permissions": ["tool.get_current_time"]},
        headers=owner_headers,
    )

    response = await client.patch(
        f"{url}/members/{manager_id}",
        json={"role_ids": [roles["admin"]["id"], strong.json()["id"]]},
        headers=await login(manager),
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "permission_escalation"


async def test_an_expired_invitation_opens_nothing(
    client, db, make_user, make_organization, login, mailbox
):
    owner = make_user("owner@example.com")
    invitee = make_user("b@example.com")
    organization_id, _ = make_organization(owner)
    for email in (invitee.email, "new@example.com"):
        await client.post(
            f"{ORGS}/{organization_id}/invitations",
            json={"email": email},
            headers=await login(owner),
        )
    db(
        "UPDATE chat_app.organization_invitations SET "
        "created_at = now() - interval '8 days', expires_at = now() - interval '1 day'"
    )

    accepted = await client.post(
        f"{INVITATIONS}/accept",
        json={"token": mailbox.token("invitation", invitee.email)},
        headers=await login(invitee),
    )
    registered = await client.post(
        f"{INVITATIONS}/register",
        json={
            "token": mailbox.token("invitation", "new@example.com"),
            "name": "Mới",
            "password": "Str0ng!pass",
        },
    )
    for response in (accepted, registered):
        assert response.status_code == 410, response.text
        assert response.json()["error"]["code"] == "invitation_expired"
    assert db("SELECT id FROM chat_app.users WHERE email = 'new@example.com'") == []
    members = db("SELECT user_id FROM chat_app.organization_members")
    assert members == [{"user_id": owner.id}]


async def test_a_departed_member_holds_no_role(
    client, db, make_user, make_organization, add_member, assign_role, login
):
    owner = make_user("owner@example.com")
    member = make_user("member@example.com")
    organization_id, _ = make_organization(owner)
    member_id = add_member(organization_id, member)
    assign_role(organization_id, member_id, "admin")

    left = await client.post(
        f"{ORGS}/{organization_id}/leave", headers=await login(member)
    )
    assert left.status_code == 204
    held = db(
        "SELECT role_id FROM chat_app.member_role_assignments "
        "WHERE member_id = %s AND is_active",
        (member_id,),
    )
    assert held == []


async def test_an_outsider_cannot_tell_the_organization_exists(
    client, make_user, make_organization, login
):
    owner, outsider = make_user("owner@example.com"), make_user("out@example.com")
    organization_id, _ = make_organization(owner)
    headers = await login(outsider)
    real = await client.get(f"{ORGS}/{organization_id}/roles", headers=headers)
    made_up = await client.get(f"{ORGS}/{uuid4()}/roles", headers=headers)
    assert (real.status_code, real.json()["error"]["code"]) == (
        made_up.status_code,
        made_up.json()["error"]["code"],
    )
    assert real.status_code == 404
