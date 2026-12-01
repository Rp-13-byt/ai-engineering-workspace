"""Unit tests for SandboxedCommandRunner and VerifiedCodingAgent sandbox integration."""

import pathlib
import sys

import pytest

from ai_workspace_api.infrastructure.sandbox import (
    SandboxedCommandRunner,
    SandboxPolicy,
    SandboxPolicyError,
)
from ai_workspace_api.modules.agent.models import AgentState, PatchProposal, VerificationResult
from ai_workspace_api.modules.agent.tools import AgentToolRegistry
from ai_workspace_api.modules.agent.verifier import SandboxTestRunner, VerifiedCodingAgent


def test_sandbox_blocks_disallowed_commands(tmp_path: pathlib.Path) -> None:
    runner = SandboxedCommandRunner(tmp_path)

    with pytest.raises(SandboxPolicyError):
        runner.run_sync(["curl", "https://example.com"])

    with pytest.raises(SandboxPolicyError):
        runner.run_sync([])


def test_sandbox_scrubs_secret_env_vars(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SUPER_SECRET_API_KEY", "sk-secret-value")
    runner = SandboxedCommandRunner(tmp_path)

    res = runner.run_sync(
        [sys.executable, "-c", "import os; print(os.environ.get('SUPER_SECRET_API_KEY', 'MISSING'))"]
    )
    assert res.succeeded is True
    assert "MISSING" in res.stdout
    assert "sk-secret-value" not in res.stdout


def test_sandbox_enforces_timeout(tmp_path: pathlib.Path) -> None:
    policy = SandboxPolicy(timeout_seconds=0.3)
    runner = SandboxedCommandRunner(tmp_path, policy=policy)

    res = runner.run_sync([sys.executable, "-c", "import time; time.sleep(2.0)"])
    assert res.succeeded is False
    assert res.timed_out is True
    assert res.exit_code == -1


@pytest.mark.asyncio
async def test_sandbox_async_run_and_agent_integration(tmp_path: pathlib.Path) -> None:
    (tmp_path / "math_ops.py").write_text("def mul(a, b):\n    return a + b\n", encoding="utf-8")
    (tmp_path / "test_math_ops.py").write_text(
        "from math_ops import mul\n\ndef test_mul():\n    assert mul(3, 4) == 12\n",
        encoding="utf-8",
    )

    sandbox = SandboxedCommandRunner(tmp_path)
    async_check = await sandbox.run([sys.executable, "-c", "print('async-ok')"])
    assert async_check.succeeded is True
    assert "async-ok" in async_check.stdout

    registry = AgentToolRegistry(tmp_path)
    agent = VerifiedCodingAgent(registry, max_attempts=2)
    test_runner = SandboxTestRunner(sandbox, test_targets=["test_math_ops.py"])

    def generator(attempt: int, last_verif: VerificationResult | None) -> list[PatchProposal]:
        if attempt == 1:
            # Still wrong on attempt 1
            return [
                PatchProposal(
                    file_path="math_ops.py",
                    original_content="def mul(a, b):\n    return a + b\n",
                    updated_content="def mul(a, b):\n    return a - b\n",
                    rationale="Attempt 1",
                )
            ]
        return [
            PatchProposal(
                file_path="math_ops.py",
                original_content="def mul(a, b):\n    return a + b\n",
                updated_content="def mul(a, b):\n    return a * b\n",
                rationale="Attempt 2 fix",
            )
        ]

    result = agent.run_repair_loop(patch_generator=generator, test_runner=test_runner)
    assert result.final_state == AgentState.COMPLETED
    assert result.attempts == 2
    assert result.verification is not None and result.verification.tests_passed is True
