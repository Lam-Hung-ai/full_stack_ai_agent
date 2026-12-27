"""The maintenance commands, run as an operator runs them."""

import sys

import pytest


@pytest.fixture
def run(pg, monkeypatch):
    def do(main, *arguments):
        monkeypatch.setattr(sys, "argv", ["command", *arguments])
        main()

    return do


def test_iam_restores_the_catalog_and_can_be_repeated(
    db, run, make_user, make_organization
):
    from app.modules.authorization.catalog import PERMISSIONS
    from app.tools.iam import main

    make_organization(make_user("owner@example.com"))
    db("DELETE FROM chat_app.role_permissions")
    db("DELETE FROM chat_app.permissions WHERE resource = 'tool'")

    for _ in range(2):
        run(main, "sync-permissions")
        (count,) = db("SELECT count(*) AS n FROM chat_app.permissions")
        assert count["n"] == len(PERMISSIONS)
        # The owner role gets everything back; no other role is touched.
        granted = db(
            "SELECT r.role_key, count(*) AS n FROM chat_app.role_permissions rp "
            "JOIN chat_app.organization_roles r ON r.id = rp.role_id "
            "GROUP BY r.role_key"
        )
        assert granted == [{"role_key": "owner", "n": len(PERMISSIONS)}]


def test_storage_cleanup_removes_only_old_unattached_files(
    db, run, make_user, monkeypatch, capsys
):
    from app.infrastructure.storage import client
    from app.tools.storage import main
    from tests.fixtures.storage import FakeStorage

    storage = FakeStorage()
    monkeypatch.setattr(client, "get_object_storage", lambda: storage)
    user = make_user("an@example.com")
    for key, age in (("private/old", "2 days"), ("private/new", "1 hour")):
        storage.objects[("ai-chat", key)] = (b"x", "text/plain")
        db(
            "INSERT INTO chat_app.stored_files (id, bucket, object_key, "
            "original_name, content_type, visibility, size_bytes, "
            "checksum_sha256, uploaded_by, created_at) VALUES "
            "(uuidv7(), 'ai-chat', %s, 'a.txt', 'text/plain', 'private', 1, "
            "repeat('0', 64), %s, now() - %s::interval)",
            (key, user.id, age),
        )

    run(main, "cleanup")

    assert storage.keys() == {"private/new"}
    kept = db("SELECT object_key FROM chat_app.stored_files")
    assert kept == [{"object_key": "private/new"}]
    assert "Removed 1 unattached" in capsys.readouterr().out
