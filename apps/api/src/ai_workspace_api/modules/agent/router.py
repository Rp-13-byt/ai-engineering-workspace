"""FastAPI REST router for Verified Coding Agent patch verification."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ai_workspace_api.core.database import get_session
from ai_workspace_api.core.dependencies import get_organization_id, require_permission
from ai_workspace_api.core.models import User
from ai_workspace_api.core.permissions import Permission
from ai_workspace_api.modules.agent.schemas import AgentVerifyRequest, AgentVerifyResponse
from ai_workspace_api.modules.agent.service import CodingAgentService

router = APIRouter(prefix="/agent", tags=["agent"])


def get_coding_agent_service(
    session: AsyncSession = Depends(get_session),
) -> CodingAgentService:
    return CodingAgentService(session)


@router.post("/verify-patches", response_model=AgentVerifyResponse)
async def verify_patches(
    payload: AgentVerifyRequest,
    organization_id: uuid.UUID = Depends(get_organization_id),
    _: User = Depends(require_permission(Permission.generate_pull_request)),
    service: CodingAgentService = Depends(get_coding_agent_service),
) -> AgentVerifyResponse:
    return await service.verify_patches(payload, organization_id)
