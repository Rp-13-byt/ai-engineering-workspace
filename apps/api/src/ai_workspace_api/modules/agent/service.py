"""Service layer for executing VerifiedCodingAgent runs inside isolated workspaces."""

from __future__ import annotations

import asyncio
import pathlib
import tempfile
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from ai_workspace_api.core.repository_scope import get_repository_for_organization
from ai_workspace_api.infrastructure.sandbox import SandboxedCommandRunner
from ai_workspace_api.modules.agent.models import AgentState, PatchProposal
from ai_workspace_api.modules.agent.schemas import (
    AgentVerifyRequest,
    AgentVerifyResponse,
    ToolCallRecordRead,
    VerificationResultRead,
)
from ai_workspace_api.modules.agent.tools import AgentToolRegistry
from ai_workspace_api.modules.agent.verifier import SandboxTestRunner, VerifiedCodingAgent


class CodingAgentService:
    """Orchestrates sandboxed patch verification and bounded repair runs for a repository."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    @staticmethod
    def _run_in_temp_workspace(payload: AgentVerifyRequest) -> AgentVerifyResponse:
        with tempfile.TemporaryDirectory(prefix="agent_verify_") as tmp_dir:
            root = pathlib.Path(tmp_dir)
            registry = AgentToolRegistry(root)

            # Seed workspace context files safely
            for rel_path, content in payload.workspace_files.items():
                seed_rec = registry.write_patch(rel_path, content)
                if not seed_rec.succeeded:
                    return AgentVerifyResponse(
                        repository_id=payload.repository_id,
                        final_state=AgentState.FAILED,
                        attempts=0,
                        max_attempts=payload.max_attempts,
                        failure_reason=seed_rec.error or f"Invalid workspace file path: {rel_path}",
                    )

            proposals = [
                PatchProposal(
                    file_path=p.file_path,
                    original_content=p.original_content,
                    updated_content=p.updated_content,
                    rationale=p.rationale,
                )
                for p in payload.patches
            ]

            test_runner = None
            if payload.run_tests:
                sandbox = SandboxedCommandRunner(root)
                test_runner = SandboxTestRunner(sandbox, test_targets=payload.test_targets)

            agent = VerifiedCodingAgent(registry, max_attempts=payload.max_attempts)
            run_result = agent.run_repair_loop(
                patch_generator=lambda _attempt, _prev: proposals,
                test_runner=test_runner,
            )

            verif_read = None
            if run_result.verification is not None:
                verif_read = VerificationResultRead(
                    passed=run_result.verification.passed,
                    syntax_valid=run_result.verification.syntax_valid,
                    tests_passed=run_result.verification.tests_passed,
                    errors=list(run_result.verification.errors),
                    test_output=run_result.verification.test_output,
                )

            return AgentVerifyResponse(
                repository_id=payload.repository_id,
                final_state=run_result.final_state,
                attempts=run_result.attempts,
                max_attempts=run_result.max_attempts,
                verification=verif_read,
                tool_calls=[
                    ToolCallRecordRead(
                        tool_name=tc.tool_name,
                        arguments=tc.arguments,
                        succeeded=tc.succeeded,
                        output=tc.output,
                        error=tc.error,
                    )
                    for tc in run_result.tool_calls
                ],
                state_history=list(run_result.state_history),
                failure_reason=run_result.failure_reason,
            )

    async def verify_patches(
        self,
        payload: AgentVerifyRequest,
        organization_id: uuid.UUID,
    ) -> AgentVerifyResponse:
        await get_repository_for_organization(
            self.session, organization_id, payload.repository_id
        )
        return await asyncio.to_thread(self._run_in_temp_workspace, payload)
