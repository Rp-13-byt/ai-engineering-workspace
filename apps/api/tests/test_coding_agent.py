"""Unit tests for the Verified Coding Agent, tool sandboxing, and repair loop."""

import pathlib

from ai_workspace_api.modules.agent.models import (
    AgentState,
    PatchProposal,
    VerificationResult,
)
from ai_workspace_api.modules.agent.tools import AgentToolRegistry
from ai_workspace_api.modules.agent.verifier import PatchVerifier, VerifiedCodingAgent


def test_tool_registry_sandboxing_blocks_traversal_and_secrets(tmp_path: pathlib.Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("def hello():\n    return 'world'\n", encoding="utf-8")
    (tmp_path / ".env").write_text("SECRET=123\n", encoding="utf-8")

    registry = AgentToolRegistry(tmp_path)

    # Valid read
    ok_read = registry.read_file("src/app.py")
    assert ok_read.succeeded is True
    assert "def hello()" in ok_read.output

    # Path traversal blocked
    escape_read = registry.read_file("../../outside.txt")
    assert escape_read.succeeded is False
    assert escape_read.error is not None and "escapes workspace root" in escape_read.error

    # Protected segment blocked
    env_read = registry.read_file(".env")
    assert env_read.succeeded is False
    assert env_read.error is not None and "denied" in env_read.error

    # Search files
    search_rec = registry.search_files("hello")
    assert search_rec.succeeded is True
    assert "src/app.py" in search_rec.output


def test_patch_verifier_syntax_and_test_runner() -> None:
    verifier = PatchVerifier()

    bad_patch = PatchProposal(
        file_path="mod.py",
        original_content="x = 1\n",
        updated_content="def broken(:\n    pass\n",
        rationale="Broken syntax",
    )
    res_bad = verifier.verify_patches([bad_patch])
    assert res_bad.passed is False
    assert res_bad.syntax_valid is False
    assert any("SyntaxError" in e for e in res_bad.errors)

    good_patch = PatchProposal(
        file_path="mod.py",
        original_content="x = 1\n",
        updated_content="x = 2\n",
        rationale="Valid update",
    )
    res_good = verifier.verify_patches([good_patch], test_runner=lambda: (True, "1 passed"))
    assert res_good.passed is True
    assert res_good.syntax_valid is True
    assert res_good.tests_passed is True
    assert res_good.test_output == "1 passed"


def test_agent_repair_loop_succeeds_after_repair(tmp_path: pathlib.Path) -> None:
    target = tmp_path / "calc.py"
    target.write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")

    registry = AgentToolRegistry(tmp_path)
    agent = VerifiedCodingAgent(registry, max_attempts=3)

    def generator(attempt: int, last_verif: VerificationResult | None) -> list[PatchProposal]:
        if attempt == 1:
            # First attempt introduces syntax error
            return [
                PatchProposal(
                    file_path="calc.py",
                    original_content="def add(a, b):\n    return a - b\n",
                    updated_content="def add(a, b):\n    return a +\n",
                    rationale="Attempt 1",
                )
            ]
        # Second attempt fixes it
        return [
            PatchProposal(
                file_path="calc.py",
                original_content="def add(a, b):\n    return a - b\n",
                updated_content="def add(a, b):\n    return a + b\n",
                rationale="Attempt 2 repair",
            )
        ]

    result = agent.run_repair_loop(
        patch_generator=generator,
        test_runner=lambda: (True, "all green"),
    )

    assert result.final_state == AgentState.COMPLETED
    assert result.attempts == 2
    assert AgentState.REPAIRING in result.state_history
    assert result.state_history[-1] == AgentState.COMPLETED
    assert "return a + b" in target.read_text(encoding="utf-8")


def test_agent_repair_loop_rolls_back_on_exhausted_attempts(tmp_path: pathlib.Path) -> None:
    original = "def stable():\n    return 42\n"
    target = tmp_path / "stable.py"
    target.write_text(original, encoding="utf-8")

    registry = AgentToolRegistry(tmp_path)
    agent = VerifiedCodingAgent(registry, max_attempts=3)

    def failing_generator(attempt: int, last_verif: VerificationResult | None) -> list[PatchProposal]:
        return [
            PatchProposal(
                file_path="stable.py",
                original_content=original,
                updated_content=f"def stable():\n    return {attempt}\n",
                rationale="Broken behavior",
            )
        ]

    result = agent.run_repair_loop(
        patch_generator=failing_generator,
        test_runner=lambda: (False, "AssertionError: expected 42"),
    )

    assert result.final_state == AgentState.FAILED
    assert result.attempts == 3
    assert result.failure_reason is not None and "rolled back" in result.failure_reason
    # Workspace must be rolled back to original content
    assert target.read_text(encoding="utf-8") == original
