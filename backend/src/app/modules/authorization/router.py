from fastapi import APIRouter

from app.infrastructure.database.session import SessionDep
from app.infrastructure.http.authentication import CurrentUser
from app.modules.authorization.schemas import PermissionListResponse
from app.modules.authorization.service import AuthorizationService

router = APIRouter(tags=["Roles"])


@router.get("/permissions", response_model=PermissionListResponse)
async def list_permissions(
    user: CurrentUser, session: SessionDep
) -> PermissionListResponse:
    """The permission catalog; the same for every organization."""
    return await AuthorizationService(session).catalog()
