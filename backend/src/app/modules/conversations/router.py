from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from ag_ui.core import BaseEvent
from ag_ui.encoder import EventEncoder
from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import StreamingResponse

from app.common.pagination import PageParams, page_params
from app.infrastructure.database.session import SessionDep, open_session
from app.infrastructure.http.authentication import CurrentUser
from app.infrastructure.http.rate_limit import user_rate_limit
from app.infrastructure.storage.dependencies import OptionalStorageDep, StorageDep
from app.modules.ai.dependencies import RunnerDep
from app.modules.conversations.attachments import AttachmentService
from app.modules.conversations.connect import ConnectService
from app.modules.conversations.export import content_disposition
from app.modules.conversations.participants import ParticipantService
from app.modules.conversations.schemas import (
    ConversationCreate,
    ConversationListResponse,
    ConversationResponse,
    ConversationSearchResponse,
    ConversationSort,
    ConversationUpdate,
    CurrentTurnUpdate,
    EditTurn,
    HistoryResponse,
    ParticipantCandidatesResponse,
    ParticipantsResponse,
    ParticipantsUpdate,
    ResumeTurn,
    SendTurn,
    SharedConversationListResponse,
    StopResponse,
)
from app.modules.conversations.search import MAX_QUERY, MIN_QUERY
from app.modules.conversations.service import ConversationService
from app.modules.conversations.turns import StartedTurn, TurnService
from app.modules.files.schemas import DownloadResponse
from app.modules.workspaces.dependencies import CurrentWorkspace

#: Each export reads every chat of the workspace.
EXPORTS_PER_HOUR = 10

router = APIRouter(tags=["Conversations"])
#: Files are read through the chat they are attached to.
files_router = APIRouter(tags=["Files"])

#: The turn routes stream AG-UI events; errors before the turn starts are JSON.
TURN_RESPONSES: dict[int | str, dict] = {200: {"content": {"text/event-stream": {}}}}


@router.post(
    "/workspaces/{workspace_id}/conversations",
    status_code=status.HTTP_201_CREATED,
    response_model=ConversationResponse,
)
async def create_conversation(
    data: ConversationCreate,
    workspace: CurrentWorkspace,
    user: CurrentUser,
    session: SessionDep,
) -> ConversationResponse:
    return await ConversationService(session).create(
        user=user, workspace=workspace, data=data
    )


@router.get(
    "/workspaces/{workspace_id}/conversations",
    response_model=ConversationListResponse,
)
async def list_conversations(
    workspace: CurrentWorkspace,
    user: CurrentUser,
    session: SessionDep,
    params: Annotated[PageParams, Depends(page_params)],
    archived: Annotated[bool, Query(description="Archived chats only")] = False,
    folder_id: Annotated[UUID | None, Query(description="Chats of one folder")] = None,
    unfiled: Annotated[bool, Query(description="Chats outside any folder")] = False,
    pinned: Annotated[
        bool | None, Query(description="Only pinned (true) or only unpinned (false)")
    ] = None,
    sort: Annotated[
        ConversationSort, Query(description="Newest activity or newest created first")
    ] = "updated",
) -> ConversationListResponse:
    """Pinned chats come first, then the newest by `sort`."""
    return await ConversationService(session).list(
        user=user,
        workspace=workspace,
        params=params,
        archived=archived,
        folder_id=folder_id,
        unfiled=unfiled,
        pinned=pinned,
        sort=sort,
    )


@router.get(
    "/workspaces/{workspace_id}/conversations/search",
    response_model=ConversationSearchResponse,
)
async def search_conversations(
    workspace: CurrentWorkspace,
    user: CurrentUser,
    session: SessionDep,
    q: Annotated[str, Query(min_length=MIN_QUERY, max_length=MAX_QUERY)],
    params: Annotated[PageParams, Depends(page_params)],
) -> ConversationSearchResponse:
    """Own chats matching `q` by title or turn text, ignoring accents and
    case; each with the newest matching turn and a snippet."""
    return await ConversationService(session).search(
        user=user, workspace=workspace, query=q, params=params
    )


@router.get(
    "/workspaces/{workspace_id}/export",
    response_class=StreamingResponse,
    responses={200: {"content": {"application/zip": {}}}},
    dependencies=[
        Depends(user_rate_limit("conversation-export", EXPORTS_PER_HOUR, window=3600))
    ],
)
async def export_conversations(
    workspace: CurrentWorkspace, user: CurrentUser, session: SessionDep
) -> StreamingResponse:
    """The caller's own chats of the workspace as a zip (JSON + Markdown)."""
    name, chunks = await ConversationService(session).export(
        user=user, workspace=workspace, session_factory=open_session
    )
    return StreamingResponse(
        chunks,
        media_type="application/zip",
        headers={"Content-Disposition": content_disposition(name)},
    )


# Fixed routes go before `/conversations/{conversation_id}`: a UUID path would
# take "shared-with-me" for an id and answer 422.
@router.get(
    "/conversations/shared-with-me", response_model=SharedConversationListResponse
)
async def list_shared_with_me(
    user: CurrentUser,
    session: SessionDep,
    params: Annotated[PageParams, Depends(page_params)],
) -> SharedConversationListResponse:
    """Chats of other members the caller was invited into, newest activity first."""
    return await ParticipantService(session).shared_with_me(user=user, params=params)


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: UUID, user: CurrentUser, session: SessionDep
) -> ConversationResponse:
    return await ConversationService(session).get(
        user=user, conversation_id=conversation_id
    )


@router.patch("/conversations/{conversation_id}", response_model=ConversationResponse)
async def update_conversation(
    conversation_id: UUID,
    data: ConversationUpdate,
    user: CurrentUser,
    session: SessionDep,
) -> ConversationResponse:
    return await ConversationService(session).update(
        user=user, conversation_id=conversation_id, data=data
    )


@router.put(
    "/conversations/{conversation_id}/current-turn",
    response_model=ConversationResponse,
)
async def put_current_turn(
    conversation_id: UUID,
    data: CurrentTurnUpdate,
    user: CurrentUser,
    session: SessionDep,
) -> ConversationResponse:
    """Move the chat's current branch to one of its turns, for every
    participant; no turn is created."""
    return await ConversationService(session).set_current_turn(
        user=user, conversation_id=conversation_id, data=data
    )


@router.get(
    "/conversations/{conversation_id}/participants",
    response_model=ParticipantsResponse,
)
async def get_participants(
    conversation_id: UUID, user: CurrentUser, session: SessionDep
) -> ParticipantsResponse:
    """The owner (first) and the members invited into the chat."""
    return await ParticipantService(session).participants(
        user=user, conversation_id=conversation_id
    )


@router.get(
    "/conversations/{conversation_id}/participant-candidates",
    response_model=ParticipantCandidatesResponse,
)
async def get_participant_candidates(
    conversation_id: UUID, user: CurrentUser, session: SessionDep
) -> ParticipantCandidatesResponse:
    """Owner only: active members of the chat's organization who may be invited."""
    return await ParticipantService(session).participant_candidates(
        user=user, conversation_id=conversation_id
    )


@router.put(
    "/conversations/{conversation_id}/participants",
    response_model=ParticipantsResponse,
)
async def put_participants(
    conversation_id: UUID,
    data: ParticipantsUpdate,
    user: CurrentUser,
    session: SessionDep,
    runner: RunnerDep,
) -> ParticipantsResponse:
    """Owner only: set the invited members (the owner is not listed). A turn a
    removed member sent is stopped."""
    return await TurnService(
        session, runner=runner, session_factory=open_session
    ).set_participants(user=user, conversation_id=conversation_id, data=data)


@router.delete(
    "/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_conversation(
    conversation_id: UUID, user: CurrentUser, session: SessionDep, runner: RunnerDep
) -> None:
    await TurnService(session, runner=runner, session_factory=open_session).delete(
        user=user, conversation_id=conversation_id
    )


@router.get("/conversations/{conversation_id}/turns", response_model=HistoryResponse)
async def get_history(
    conversation_id: UUID,
    user: CurrentUser,
    session: SessionDep,
    from_turn_id: Annotated[
        UUID | None,
        Query(description="Open the branch through this turn instead"),
    ] = None,
) -> HistoryResponse:
    return await ConversationService(session).history(
        user=user, conversation_id=conversation_id, from_turn_id=from_turn_id
    )


@router.post(
    "/conversations/{conversation_id}/turns",
    response_class=StreamingResponse,
    responses=TURN_RESPONSES,
)
async def send_turn(
    conversation_id: UUID,
    data: SendTurn,
    request: Request,
    user: CurrentUser,
    session: SessionDep,
    runner: RunnerDep,
    storage: OptionalStorageDep,
) -> StreamingResponse:
    """Start an assistant turn and stream it as AG-UI events.

    Errors before the turn starts are JSON (401/403/404/409/422). Leaving the
    stream only detaches this subscriber; the turn continues and is saved.
    """
    turn = await TurnService(
        session, runner=runner, session_factory=open_session, storage=storage
    ).send(user=user, conversation_id=conversation_id, data=data)
    return _turn_stream(turn, request)


@router.post(
    "/conversations/{conversation_id}/turns/{turn_id}/edit",
    response_class=StreamingResponse,
    responses=TURN_RESPONSES,
)
async def edit_turn(
    conversation_id: UUID,
    turn_id: UUID,
    data: EditTurn,
    request: Request,
    user: CurrentUser,
    session: SessionDep,
    runner: RunnerDep,
    storage: OptionalStorageDep,
) -> StreamingResponse:
    """Answer a new version of a user question; the old branch stays."""
    turn = await TurnService(
        session, runner=runner, session_factory=open_session, storage=storage
    ).edit(user=user, conversation_id=conversation_id, turn_id=turn_id, data=data)
    return _turn_stream(turn, request)


@router.post(
    "/conversations/{conversation_id}/turns/{turn_id}/regenerate",
    response_class=StreamingResponse,
    responses=TURN_RESPONSES,
)
async def regenerate_turn(
    conversation_id: UUID,
    turn_id: UUID,
    request: Request,
    user: CurrentUser,
    session: SessionDep,
    runner: RunnerDep,
    storage: OptionalStorageDep,
) -> StreamingResponse:
    """Answer the same question again beside the given assistant turn."""
    turn = await TurnService(
        session, runner=runner, session_factory=open_session, storage=storage
    ).regenerate(user=user, conversation_id=conversation_id, turn_id=turn_id)
    return _turn_stream(turn, request)


@router.post(
    "/conversations/{conversation_id}/turns/{turn_id}/resume",
    response_class=StreamingResponse,
    responses=TURN_RESPONSES,
)
async def resume_turn(
    conversation_id: UUID,
    turn_id: UUID,
    data: ResumeTurn,
    request: Request,
    user: CurrentUser,
    session: SessionDep,
    runner: RunnerDep,
    storage: OptionalStorageDep,
) -> StreamingResponse:
    """Answer what a paused assistant waits on and continue the same turn."""
    # Storage too: the continued turn may create files (D06).
    turn = await TurnService(
        session, runner=runner, session_factory=open_session, storage=storage
    ).resume(user=user, conversation_id=conversation_id, turn_id=turn_id, data=data)
    return _turn_stream(turn, request)


@router.post(
    "/conversations/{conversation_id}/turns/{turn_id}/stop",
    response_model=StopResponse,
)
async def stop_turn(
    conversation_id: UUID,
    turn_id: UUID,
    user: CurrentUser,
    session: SessionDep,
    runner: RunnerDep,
) -> StopResponse:
    """Stop an assistant turn, keeping what it produced so far."""
    return await TurnService(session, runner=runner, session_factory=open_session).stop(
        user=user, conversation_id=conversation_id, turn_id=turn_id
    )


@router.post(
    "/conversations/{conversation_id}/connect",
    response_class=StreamingResponse,
    responses=TURN_RESPONSES,
)
async def connect(
    conversation_id: UUID,
    request: Request,
    user: CurrentUser,
    session: SessionDep,
    runner: RunnerDep,
) -> StreamingResponse:
    """The latest state of the chat, then the running turn if there is one.
    Read only: no model is called and nothing is started or resumed."""
    events = await ConnectService(
        session, live=runner.live, session_factory=open_session
    ).open(user=user, conversation_id=conversation_id)
    return _event_stream(events, request)


@files_router.get(
    "/conversations/{conversation_id}/files/{file_id}",
    response_model=DownloadResponse,
)
async def download_file(
    conversation_id: UUID,
    file_id: UUID,
    user: CurrentUser,
    session: SessionDep,
    storage: StorageDep,
) -> DownloadResponse:
    """A short-lived link to a file attached in a chat the user owns."""
    return await AttachmentService(session, storage).download(
        user=user, conversation_id=conversation_id, file_id=file_id
    )


def _turn_stream(turn: StartedTurn, request: Request) -> StreamingResponse:
    return _event_stream(turn.stream.subscribe(), request)


def _event_stream(
    source: AsyncIterator[BaseEvent], request: Request
) -> StreamingResponse:
    encoder = EventEncoder(accept=request.headers.get("accept", ""))

    async def events():
        async for event in source:
            yield encoder.encode(event)

    return StreamingResponse(
        events(),
        media_type=encoder.get_content_type(),
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
