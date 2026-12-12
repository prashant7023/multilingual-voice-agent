"""POST /tools/{tool_name}: the agent's only route to bank data."""

from fastapi import APIRouter, Depends, HTTPException, status

from aus_bank.api.deps import (
    AuditDep,
    DbDep,
    KeysDep,
    KnowledgeDep,
    PolicyDep,
    SessionsDep,
    SettingsDep,
    require_agent_token,
)
from aus_bank.control.gateway import UnknownCall, handle_tool_call
from aus_shared.api import ToolCallRequest
from aus_shared.envelope import ToolResult
from aus_shared.tools import ToolName

router = APIRouter(prefix="/tools", tags=["tools"], dependencies=[Depends(require_agent_token)])


@router.post("/{tool_name}", response_model=ToolResult, response_model_exclude_none=True)
async def call_tool(
    tool_name: str,
    body: ToolCallRequest,
    sessions: SessionsDep,
    policy: PolicyDep,
    audit: AuditDep,
    settings: SettingsDep,
    db: DbDep,
    knowledge: KnowledgeDep,
    keys: KeysDep,
) -> ToolResult:
    try:
        name = ToolName(tool_name)
    except ValueError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"unknown tool {tool_name}") from None
    try:
        return await handle_tool_call(
            name, body, sessions=sessions, policy=policy, audit=audit, settings=settings,
            db=db, knowledge=knowledge, keys=keys,
        )  # fmt: skip
    except UnknownCall:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no live session for this call") from None
