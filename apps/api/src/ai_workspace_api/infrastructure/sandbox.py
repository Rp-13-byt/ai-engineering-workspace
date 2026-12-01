"""Sandboxed command execution infrastructure for isolated verification runs."""

from __future__ import annotations

import asyncio
import os
import pathlib
import subprocess
import time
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


class SandboxedCommandRunner:
    """Executes allowlisted verification commands inside a restricted working directory."""

    def __init__(
        self,
        workspace_root: pathlib.Path | str,
        policy: SandboxPolicy | None = None,
    ) -> None:
        self.workspace_root = pathlib.Path(workspace_root).resolve()
        self.policy = policy or SandboxPolicy()

    def validate_command(self, command: list[str]) -> None:
        if not command:
            raise SandboxPolicyError("Command cannot be empty")

        executable_name = pathlib.Path(command[0]).stem.lower()
        allowed = {cmd.lower() for cmd in self.policy.allowed_commands}
        if executable_name not in allowed:
            raise SandboxPolicyError(
                f"Command '{command[0]}' is not in sandbox allowlist: {sorted(allowed)}"
            )

    def build_sanitized_env(self, extra_env: dict[str, str] | None = None) -> dict[str, str]:
        sanitized: dict[str, str] = {}
        for key in self.policy.env_allowlist:
            if key in os.environ:
                sanitized[key] = os.environ[key]

        sanitized["PYTHONDONTWRITEBYTECODE"] = "1"
        if not self.policy.allow_network:
            sanitized["NO_PROXY"] = "*"

        if extra_env:
            for k, v in extra_env.items():
                if k in self.policy.env_allowlist or k in {"PYTHONPATH", "PYTEST_DISABLE_PLUGIN_AUTOLOAD"}:
                    sanitized[k] = v
        return sanitized

    def run_sync(
        self,
        command: list[str],
        extra_env: dict[str, str] | None = None,
    ) -> SandboxExecutionResult:
        self.validate_command(command)
        env = self.build_sanitized_env(extra_env=extra_env)
        start = time.monotonic()

        try:
            proc = subprocess.run(  # noqa: S603 - validated against allowlist above
                command,
                cwd=str(self.workspace_root),
                env=env,
                shell=False,
                capture_output=True,
                text=True,
                timeout=self.policy.timeout_seconds,
            )
            duration = round(time.monotonic() - start, 3)
            return SandboxExecutionResult(
                command=list(command),
                exit_code=proc.returncode,
                stdout=(proc.stdout or "")[: self.policy.max_output_chars],
                stderr=(proc.stderr or "")[: self.policy.max_output_chars],
                timed_out=False,
                duration_seconds=duration,
            )
        except subprocess.TimeoutExpired as exc:
            duration = round(time.monotonic() - start, 3)
            out = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            err = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
            return SandboxExecutionResult(
                command=list(command),
                exit_code=-1,
                stdout=out[: self.policy.max_output_chars],
                stderr=err[: self.policy.max_output_chars],
                timed_out=True,
                duration_seconds=duration,
            )

    async def run(
        self,
        command: list[str],
        extra_env: dict[str, str] | None = None,
    ) -> SandboxExecutionResult:
        return await asyncio.to_thread(self.run_sync, command, extra_env)
