import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AnalyzeChangeForm } from "@/components/changelens/analyze-change-form";

vi.mock("@/lib/api", () => ({
  ApiError: class ApiError extends Error {},
  api: {
    analyzeChange: vi.fn()
  }
}));

describe("AnalyzeChangeForm", () => {
  it("renders inputs for base SHA, head SHA, selection mode, and unified diff", () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <AnalyzeChangeForm repositoryId="22222222-2222-2222-2222-222222222222" />
      </QueryClientProvider>
    );

    expect(screen.getByText("Base SHA")).toBeInTheDocument();
    expect(screen.getByText("Head SHA")).toBeInTheDocument();
    expect(screen.getByText("Test Selection Mode")).toBeInTheDocument();
    expect(screen.getByText("Unified Diff")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Run Risk Analysis/i })).toBeInTheDocument();
  });
});
