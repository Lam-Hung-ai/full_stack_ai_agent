from pydantic import BaseModel


class PermissionResponse(BaseModel):
    #: `resource.action`, the form roles list their permissions in.
    key: str
    resource: str
    action: str
    description: str | None


class PermissionListResponse(BaseModel):
    data: list[PermissionResponse]
