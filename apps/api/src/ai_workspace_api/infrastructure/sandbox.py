"""Sandboxed command execution infrastructure for isolated verification runs."""

from __future__ import annotations

from dataclasses import dataclass, field


class SandboxPolicyError(Exception):
    """Raised when a command violates sandbox execution or allowlist policies."""


@dataclass(frozen=True)
class SandboxPolicy:
    timeout_seconds: float = 30.0
    max_output_chars: int = 20_000
    allow_network: bool = False
    allowed_commands: tuple[str, ...] = ("python", "python3", "pytest", "ruff")
    env_allowlist: tuple[str, ...] = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "PYTHONPATH")


@dataclass(frozen=True)
class SandboxExecutionResult:
    command: list[str]
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False
    duration_seconds: float = 0.0
    metadata: dict[str, str] = field(default_factory=dict)

    @property
    def succeeded(self) -> bool:
        return self.exit_code == 0 and not self.timed_out
