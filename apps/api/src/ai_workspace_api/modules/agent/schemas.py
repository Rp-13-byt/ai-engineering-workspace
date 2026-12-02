"""Pydantic schemas for Verified Coding Agent API requests and responses."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, Field

from ai_workspace_api.modules.agent.models import AgentState


class PatchProposalInput(BaseModel):
    file_path: str = Field(min_length=1, max_length=500)
    original_content: str = ""
    updated_content: str
    rationale: str = Field(default="", max_length=2000)


class AgentVerifyRequest(BaseModel):
    repository_id: uuid.UUID
    patches: list[PatchProposalInput] = Field(min_length=1, max_length=25)
    workspace_files: dict[str, str] = Field(default_factory=dict)
    test_targets: list[str] = Field(default_factory=list)
    run_tests: bool = False
    max_attempts: int = Field(default=1, ge=1, le=3)


class ToolCallRecordRead(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    succeeded: bool
    output: str = ""
    error: str | None = None


class VerificationResultRead(BaseModel):
    passed: bool
    syntax_valid: bool
    tests_passed: bool
    errors: list[str] = Field(default_factory=list)
    test_output: str = ""


class AgentVerifyResponse(BaseModel):
    repository_id: uuid.UUID
    final_state: AgentState
    attempts: int
    max_attempts: int
    verification: VerificationResultRead | None = None
    tool_calls: list[ToolCallRecordRead] = Field(default_factory=list)
    state_history: list[AgentState] = Field(default_factory=list)
    failure_reason: str | None = None
