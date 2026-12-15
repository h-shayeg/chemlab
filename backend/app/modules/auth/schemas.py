from typing import Literal

from pydantic import BaseModel, Field

from app.modules.workspaces.schemas import UserOut, WorkspaceOut


class TelegramAuthIn(BaseModel):
    init_data: str = Field(min_length=1, max_length=4096)


class AuthOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = Field(default="bearer")
    expires_in: int
    user: UserOut
    workspaces: list[WorkspaceOut]


class GateOut(BaseModel):
    member: bool
    channel_url: str
