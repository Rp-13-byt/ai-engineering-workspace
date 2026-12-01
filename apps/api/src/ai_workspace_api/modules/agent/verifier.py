"""Deterministic patch verification and bounded self-repair loop for the Coding Agent."""

from __future__ import annotations

import ast
import sys
from collections.abc import Callable

from ai_workspace_api.infrastructure.sandbox import (
    SandboxedCommandRunner,
    SandboxPolicyError,
)
from ai_workspace_api.modules.agent.models import (
    AgentRunResult,
    AgentState,
    PatchProposal,
    ToolCallRecord,
    VerificationResult,
)
from ai_workspace_api.modules.agent.tools import AgentToolRegistry


class PatchVerifier:
    """Validates syntax and executes deterministic test suites on proposed patches."""

    @staticmethod
    def check_python_syntax(content: str, filename: str = "<patch>") -> tuple[bool, str | None]:
        try:
            ast.parse(content, filename=filename)
            return True, None
        except SyntaxError as exc:
            return False, f"SyntaxError in {filename} at line {exc.lineno}: {exc.msg}"

    def verify_patches(
        self,
        patches: list[PatchProposal],
        test_runner: Callable[[], tuple[bool, str]] | None = None,
    ) -> VerificationResult:
        errors: list[str] = []
        syntax_valid = True

        for patch in patches:
            if patch.file_path.endswith(".py"):
                ok, err = self.check_python_syntax(patch.updated_content, patch.file_path)
                if not ok and err:
                    syntax_valid = False
                    errors.append(err)

        if not syntax_valid:
            return VerificationResult(
                passed=False,
                syntax_valid=False,
                tests_passed=False,
                errors=errors,
            )

        if test_runner is not None:
            tests_ok, output = test_runner()
            if not tests_ok:
                errors.append("Test suite verification failed")
            return VerificationResult(
                passed=tests_ok,
                syntax_valid=True,
                tests_passed=tests_ok,
                errors=errors,
                test_output=output,
            )

        return VerificationResult(
            passed=True,
            syntax_valid=True,
            tests_passed=True,
            errors=[],
        )


class VerifiedCodingAgent:
    """Executes a bounded apply -> verify -> repair loop with automatic rollback on failure."""

    def __init__(
        self,
        tool_registry: AgentToolRegistry,
        verifier: PatchVerifier | None = None,
        max_attempts: int = 3,
    ) -> None:
        self.tool_registry = tool_registry
        self.verifier = verifier or PatchVerifier()
        self.max_attempts = max(1, max_attempts)

    def run_repair_loop(
        self,
        patch_generator: Callable[[int, VerificationResult | None], list[PatchProposal]],
        test_runner: Callable[[], tuple[bool, str]] | None = None,
    ) -> AgentRunResult:
        state_history: list[AgentState] = [AgentState.PLANNING]
        tool_calls: list[ToolCallRecord] = []
        last_verification: VerificationResult | None = None
        last_patches: list[PatchProposal] = []
        originals_backup: dict[str, str] = {}

        for attempt in range(1, self.max_attempts + 1):
            state_history.append(AgentState.PATCHING)
            proposals = patch_generator(attempt, last_verification)
            last_patches = proposals

            if not proposals:
                state_history.append(AgentState.FAILED)
                return AgentRunResult(
                    final_state=AgentState.FAILED,
                    attempts=attempt,
                    max_attempts=self.max_attempts,
                    applied_patches=[],
                    verification=last_verification,
                    tool_calls=tool_calls,
                    state_history=state_history,
                    failure_reason="No patch proposals generated",
                )

            for patch in proposals:
                if patch.file_path not in originals_backup:
                    originals_backup[patch.file_path] = patch.original_content

                record = self.tool_registry.write_patch(patch.file_path, patch.updated_content)
                tool_calls.append(record)
                if not record.succeeded:
                    state_history.append(AgentState.FAILED)
                    return AgentRunResult(
                        final_state=AgentState.FAILED,
                        attempts=attempt,
                        max_attempts=self.max_attempts,
                        applied_patches=proposals,
                        verification=last_verification,
                        tool_calls=tool_calls,
                        state_history=state_history,
                        failure_reason=record.error or "Tool policy violation",
                    )

            state_history.append(AgentState.VERIFYING)
            last_verification = self.verifier.verify_patches(proposals, test_runner=test_runner)

            if last_verification.passed:
                state_history.append(AgentState.COMPLETED)
                return AgentRunResult(
                    final_state=AgentState.COMPLETED,
                    attempts=attempt,
                    max_attempts=self.max_attempts,
                    applied_patches=proposals,
                    verification=last_verification,
                    tool_calls=tool_calls,
                    state_history=state_history,
                )

            if attempt < self.max_attempts:
                state_history.append(AgentState.REPAIRING)

        # Rollback changes if all repair attempts exhausted
        for fpath, original in originals_backup.items():
            rollback_rec = self.tool_registry.write_patch(fpath, original)
            tool_calls.append(rollback_rec)

        state_history.append(AgentState.FAILED)
        return AgentRunResult(
            final_state=AgentState.FAILED,
            attempts=self.max_attempts,
            max_attempts=self.max_attempts,
            applied_patches=last_patches,
            verification=last_verification,
            tool_calls=tool_calls,
            state_history=state_history,
            failure_reason="Exhausted maximum repair attempts; workspace rolled back",
        )


class SandboxTestRunner:
    """Executes pytest verification inside a SandboxedCommandRunner."""

    def __init__(
        self,
        sandbox: SandboxedCommandRunner,
        test_targets: list[str] | None = None,
    ) -> None:
        self.sandbox = sandbox
        self.test_targets = test_targets or []

    def __call__(self) -> tuple[bool, str]:
        cmd = [sys.executable, "-m", "pytest", "-q", *self.test_targets]
        try:
            res = self.sandbox.run_sync(cmd)
        except SandboxPolicyError as exc:
            return False, str(exc)

        combined = "\n".join(part for part in (res.stdout, res.stderr) if part).strip()
        if res.timed_out:
            return False, f"Test run timed out after {res.duration_seconds}s\n{combined}"
        return res.succeeded, combined
