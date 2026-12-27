import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager, suppress

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config.settings import get_settings
from app.infrastructure import background, redis
from app.infrastructure.database.session import dispose_engine
from app.infrastructure.http.error_handlers import install_handlers
from app.infrastructure.http.openapi import operation_id
from app.infrastructure.http.request_context import RequestIdMiddleware
from app.infrastructure.logging import configure_logging
from app.modules.ai.observability.tracing import flush_traces
from app.modules.ai.runtime.agui import turn_agent
from app.modules.ai.runtime.live import LiveStore
from app.modules.ai.runtime.runner import Runner
from app.modules.auth.router import router as auth_router
from app.modules.auth.router import users_router
from app.modules.auth.service import authenticate
from app.modules.authorization.router import router as authorization_router
from app.modules.conversations.router import files_router as chat_files_router
from app.modules.conversations.router import router as conversations_router
from app.modules.files.router import router as files_router
from app.modules.folders.router import router as folders_router
from app.modules.llm.router import router as llm_router
from app.modules.organizations.router import (
    invitations_router,
    members_router,
    roles_router,
)
from app.modules.organizations.router import router as organizations_router
from app.modules.shares.router import links_router as share_links_router
from app.modules.shares.router import router as shares_router
from app.modules.workspaces.router import router as workspaces_router

configure_logging()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    settings = get_settings()
    client = redis.create_redis()
    runner = Runner(
        agent_factory=turn_agent,
        max_concurrent=settings.max_concurrent_turns,
        max_queued=settings.max_queued_turns,
        live=LiveStore(client),
    )
    app.state.runner = runner
    #: Shared counters (rate limits) across processes.
    app.state.redis = client
    stops = asyncio.create_task(runner.listen_for_stops(), name="turn-stop-listener")
    yield
    # Let running turns finish and save before the process exits.
    await runner.shutdown(timeout=settings.shutdown_grace_seconds)
    # Then work started after a commit (a chat's name), on a short leash.
    await background.drain(timeout=5)
    stops.cancel()
    with suppress(asyncio.CancelledError):
        await stops
    await client.aclose()
    await dispose_engine()
    flush_traces()


app = FastAPI(
    title="Agent Backend",
    version="0.1.0",
    lifespan=lifespan,
    generate_unique_id_function=operation_id,
)

#: Port of `infrastructure/http/authentication.py`, implemented by the auth module.
app.state.authenticate = authenticate

# Order matters: install_handlers adds the unhandled-error middleware, which
# must sit inside CORS so 500 responses still carry CORS headers. The request
# id middleware wraps everything so every response and log line has an id.
install_handlers(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().allowed_origins,
    allow_credentials=True,
    # The browser normally calls through the Next rewrite, same origin, and CORS
    # is not involved; these are the methods and headers the app uses if a page
    # on another allowed origin calls the API directly.
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=[
        "Accept",
        "Authorization",
        "Content-Type",
        "Last-Event-ID",
        "X-Request-Id",
        "X-Session-Mode",
    ],
    expose_headers=["X-Request-Id"],
)
app.add_middleware(RequestIdMiddleware)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(workspaces_router)
api_router.include_router(conversations_router)
api_router.include_router(folders_router)
api_router.include_router(files_router)
api_router.include_router(chat_files_router)
api_router.include_router(organizations_router)
api_router.include_router(members_router)
api_router.include_router(invitations_router)
api_router.include_router(authorization_router)
api_router.include_router(roles_router)
api_router.include_router(shares_router)
api_router.include_router(share_links_router)
api_router.include_router(llm_router)
app.include_router(api_router)


@app.get("/health", tags=["Health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
