"""The throwaway PostgreSQL every database test runs on."""

import socket

from tests.support import postgres


def test_a_port_taken_in_the_meantime_is_replaced(monkeypatch):
    # Test processes start at the same time: one may take the port another
    # just found free.
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        ports = iter([taken.getsockname()[1], postgres.free_port()])
        monkeypatch.setattr(postgres, "free_port", lambda: next(ports))

        with postgres.temporary_postgres() as (_, connection):
            assert connection.execute("SELECT 1").fetchone() == (1,)
