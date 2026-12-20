"""Probe: schema hien tai co cho nguoi KHAC chu gan file vao turn cua chat khong?

Chay: cd backend && uv run --frozen python ../work/<WID>/probes/probe_participant_file_scope.py
Ky vong neu an toan cho tinh nang: link thanh cong. Neu fail -> trigger
assert_chat_file_scope/guard_turn_file can sua (migration, R3).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
import psycopg  # noqa: E402

from tests.support.postgres import apply_schema, temporary_postgres  # noqa: E402


def main() -> None:
    with temporary_postgres("impact-probe-") as (url, conn):
        apply_schema(conn)
        q = lambda sql, *a: conn.execute(sql, a).fetchall()  # noqa: E731
        owner = q("INSERT INTO chat_app.users(name,email) VALUES('Owner','o@x.io') RETURNING id")[0][0]
        guest = q("INSERT INTO chat_app.users(name,email) VALUES('Guest','g@x.io') RETURNING id")[0][0]
        org = q("INSERT INTO chat_app.organizations(name,created_by) VALUES('Org',%s) RETURNING id", owner)[0][0]
        # trigger provision_organization da them nguoi tao lam thanh vien
        q("INSERT INTO chat_app.organization_members(organization_id,user_id) VALUES(%s,%s) RETURNING id", org, guest)
        ws = q("SELECT id FROM chat_app.workspaces WHERE organization_id=%s", org)[0][0]
        conv = q("INSERT INTO chat_app.conversations(workspace_id,owner_user_id) VALUES(%s,%s) RETURNING id", ws, owner)[0][0]
        for who, uploader in (("owner (doi chung)", owner), ("guest", guest)):
            f = q(
                "INSERT INTO chat_app.stored_files(bucket,object_key,original_name,content_type,visibility,size_bytes,uploaded_by)"
                " VALUES('bucket-a',%s,'a.txt','text/plain','private',1,%s) RETURNING id",
                f"private/x/{who[:3]}", uploader)[0][0]
            conn.autocommit = False
            try:
                t = q("INSERT INTO chat_app.turns(conversation_id,role,status,content) VALUES(%s,'user','pending',%s::jsonb) RETURNING id", conv, '[{"id":"m1","role":"user","content":"hi"}]')[0][0]
                conn.execute("INSERT INTO chat_app.turn_files(turn_id,stored_file_id) VALUES(%s,%s)", (t, f))
                print(f"RESULT {who}: linked OK")
            except psycopg.Error as e:
                print(f"RESULT {who}: REFUSED ->", str(e).splitlines()[0])
            finally:
                conn.rollback()
                conn.autocommit = True


main()
