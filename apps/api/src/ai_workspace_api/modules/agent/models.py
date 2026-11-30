"""Verified Coding Agent data models and state machine definitions."""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import Any


class AgentState(str, enum.Enum):
    IDLE = "idle"
    PLANNING = "planning"
    PATCHING = "patching"
    VERIFYING = "verifying"
    REPAIRING = "repairing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(frozen=True)
class ToolCallRecord:
    tool_name: str
    arguments: dict[str, Any]
    succeeded: bool
    output: str
    error: str | None = None


@dataclass(frozen=True)
class PatchProposal:
    file_path: str
    original_content: str
    updated_content: str
    rationale: str


@dataclass(frozen=True)
class VerificationResult:
    passed: bool
    syntax_valid: bool
    tests_passed: bool
    errors: list[str] = field(default_factory=list)
    test_output: str = ""


@dataclass(frozen=True)
class AgentRunResult:
    final_state: AgentState
    attempts: int
    max_attempts: int
    applied_patches: list[PatchProposal] = field(default_factory=list)
    verification: VerificationResult | None = None
    tool_calls: list[ToolCallRecord] = field(default_factory=list)
    state_history: list[AgentState] = field(default_factory=list)
    failure_reason: str | None = None
