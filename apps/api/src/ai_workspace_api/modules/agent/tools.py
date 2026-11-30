"""Safe tool registry with workspace boundary enforcement for the Coding Agent."""

from __future__ import annotations

import pathlib

from ai_workspace_api.modules.agent.models import ToolCallRecord


class ToolPolicyError(Exception):
    """Raised when a tool call violates workspace sandboxing or security policies."""


class AgentToolRegistry:
    """Provides bounded, sandboxed file read, search, and patch tools inside a workspace root."""

    DEFAULT_BLOCKED_SEGMENTS = (".git", ".env", "__pycache__", "node_modules")

    def __init__(
        self,
        workspace_root: pathlib.Path | str,
        blocked_segments: tuple[str, ...] = DEFAULT_BLOCKED_SEGMENTS,
    ) -> None:
        self.workspace_root = pathlib.Path(workspace_root).resolve()
        self.blocked_segments = blocked_segments

    def _resolve_safe_path(self, relative_path: str) -> pathlib.Path:
        candidate = (self.workspace_root / relative_path).resolve()
        if not candidate.is_relative_to(self.workspace_root):
            raise ToolPolicyError(f"Path '{relative_path}' escapes workspace root")

        parts = candidate.relative_to(self.workspace_root).parts
        for segment in self.blocked_segments:
            if any(part == segment or part.startswith(f"{segment}.") for part in parts):
                raise ToolPolicyError(f"Access to protected path segment '{segment}' is denied")

        return candidate

    def read_file(self, relative_path: str, max_chars: int = 20_000) -> ToolCallRecord:
        try:
            target = self._resolve_safe_path(relative_path)
            if not target.is_file():
                return ToolCallRecord(
                    tool_name="read_file",
                    arguments={"path": relative_path},
                    succeeded=False,
                    output="",
                    error=f"File not found: {relative_path}",
                )
            content = target.read_text(encoding="utf-8")[:max_chars]
            return ToolCallRecord(
                tool_name="read_file",
                arguments={"path": relative_path},
                succeeded=True,
                output=content,
            )
        except ToolPolicyError as exc:
            return ToolCallRecord(
                tool_name="read_file",
                arguments={"path": relative_path},
                succeeded=False,
                output="",
                error=str(exc),
            )

    def write_patch(self, relative_path: str, new_content: str) -> ToolCallRecord:
        try:
            target = self._resolve_safe_path(relative_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(new_content, encoding="utf-8")
            return ToolCallRecord(
                tool_name="write_patch",
                arguments={"path": relative_path, "bytes": len(new_content.encode("utf-8"))},
                succeeded=True,
                output=f"Updated {relative_path}",
            )
        except ToolPolicyError as exc:
            return ToolCallRecord(
                tool_name="write_patch",
                arguments={"path": relative_path},
                succeeded=False,
                output="",
                error=str(exc),
            )

    def search_files(self, query: str, max_results: int = 25) -> ToolCallRecord:
        matches: list[str] = []
        for path in self.workspace_root.rglob("*.py"):
            rel_parts = path.relative_to(self.workspace_root).parts
            if any(seg in rel_parts for seg in self.blocked_segments):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            if query in text:
                matches.append(path.relative_to(self.workspace_root).as_posix())
                if len(matches) >= max_results:
                    break

        return ToolCallRecord(
            tool_name="search_files",
            arguments={"query": query},
            succeeded=True,
            output="\n".join(matches),
        )
