"""Stopping the app leaves no database connection behind."""


async def test_the_database_pool_closes_with_the_app(pg, make_redis, monkeypatch):
    from sqlalchemy import text

    from app.infrastructure import redis
    from app.infrastructure.database.session import get_engine, open_session
    from app.main import app

    monkeypatch.setattr(redis, "create_redis", make_redis)
    async with app.router.lifespan_context(app):
        async with open_session() as session:
            await session.execute(text("SELECT 1"))
        engine = get_engine()
        assert engine.pool.checkedin() == 1  # pyrefly: ignore[missing-attribute]
    assert get_engine.cache_info().currsize == 0
    assert engine.pool.checkedin() == 0  # pyrefly: ignore[missing-attribute]
