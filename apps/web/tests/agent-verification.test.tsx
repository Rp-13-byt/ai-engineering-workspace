import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AgentVerificationPanel } from "@/components/changelens/agent-verification-panel";
import { ChangeLensWorkspace } from "@/components/changelens/changelens-workspace";
import type { AgentVerifyResponse, Repository } from "@/types/api";

vi.mock("@/lib/api", () => ({
  ApiError: class ApiError extends Error {},
  api: {
    listChangeAnalyses: vi.fn(async () => ({ items: [], total: 0 }))
  }
}));

const completedRun: AgentVerifyResponse = {
  repository_id: "22222222-2222-2222-2222-222222222222",
  final_state: "completed",
  attempts: 2,
  max_attempts: 3,
  verification: {
    passed: true,
    syntax_valid: true,
    tests_passed: true,
    errors: [],
    test_output: "5 passed"
  },
  tool_calls: [
    {
      tool_name: "write_patch",
      arguments: { path: "calc.py" },
      succeeded: true,
      output: "Updated calc.py",
      error: null
    }
  ],
  state_history: ["planning", "patching", "verifying", "repairing", "completed"],
  failure_reason: null
};

const failedRun: AgentVerifyResponse = {
  repository_id: "22222222-2222-2222-2222-222222222222",
  final_state: "failed",
  attempts: 3,
  max_attempts: 3,
  verification: {
    passed: false,
    syntax_valid: true,
    tests_passed: false,
    errors: ["Test suite verification failed"],
    test_output: "1 failed"
  },
  tool_calls: [],
  state_history: ["planning", "patching", "verifying", "failed"],
  failure_reason: "Exhausted maximum repair attempts; workspace rolled back"
};

const sampleRepo: Repository = {
  id: "22222222-2222-2222-2222-222222222222",
  organization_id: "33333333-3333-3333-3333-333333333333",
  provider: "github",
  owner: "acme",
  name: "core-api",
  default_branch: "main",
  remote_url: "https://github.com/acme/core-api.git",
  indexing_status: "indexed",
  last_indexed_commit: "abc1234",
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z"
};

describe("AgentVerificationPanel & ChangeLensWorkspace", () => {
  it("renders empty state when no agent run is present", () => {
    render(<AgentVerificationPanel run={null} />);
    expect(screen.getByText("Verified Coding Agent")).toBeInTheDocument();
    expect(screen.getByText("No agent patch verification run executed yet.")).toBeInTheDocument();
  });

  it("renders completed agent run with syntax/test status and tool calls", () => {
    render(<AgentVerificationPanel run={completedRun} />);
    expect(screen.getByText("completed (2/3 attempts)")).toBeInTheDocument();
    expect(screen.getByText("Valid")).toBeInTheDocument();
    expect(screen.getByText("Passed")).toBeInTheDocument();
    expect(screen.getByText("write_patch")).toBeInTheDocument();
  });

  it("renders rollback alert on failed agent run", () => {
    render(<AgentVerificationPanel run={failedRun} />);
    expect(screen.getByText("failed (3/3 attempts)")).toBeInTheDocument();
    expect(
      screen.getByText("Exhausted maximum repair attempts; workspace rolled back")
    ).toBeInTheDocument();
  });

  it("renders ChangeLensWorkspace prompt when no repository is selected", () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <ChangeLensWorkspace repository={null} />
      </QueryClientProvider>
    );
    expect(screen.getByText("ChangeLens Risk & Test Intelligence")).toBeInTheDocument();
    expect(
      screen.getByText(
        "Select a repository to inspect evidence-based change risk assessments and test plans."
      )
    ).toBeInTheDocument();
  });

  it("renders ChangeLensWorkspace with repository header when selected", async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <ChangeLensWorkspace repository={sampleRepo} />
      </QueryClientProvider>
    );
    expect(screen.getByText("acme/core-api")).toBeInTheDocument();
  });
});
