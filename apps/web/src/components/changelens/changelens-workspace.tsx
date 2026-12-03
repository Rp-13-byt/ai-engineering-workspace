"use client";

import { Shield } from "lucide-react";

import { useChangeAnalyses } from "@/lib/changelens-hooks";
import type { Repository } from "@/types/api";

import { FindingsPanel } from "./findings-panel";
import { RiskBreakdownCard } from "./risk-breakdown-card";
import { TestPlanViewer } from "./test-plan-viewer";

type ChangeLensWorkspaceProps = {
  repository: Repository | null;
};

export function ChangeLensWorkspace({ repository }: ChangeLensWorkspaceProps) {
  const analysesQuery = useChangeAnalyses(repository?.id ?? null);
  const latestAnalysis = analysesQuery.data?.items?.[0] ?? null;

  return (
    <section
      aria-label="ChangeLens Risk Intelligence"
      className="col-span-full rounded-none border border-border bg-panel p-4"
    >
      <div className="flex items-center justify-between border-b border-border pb-3">
        <div className="flex items-center gap-2">
          <Shield className="h-4 w-4 text-indigo-500" aria-hidden="true" />
          <h2 className="text-sm font-semibold">ChangeLens Risk &amp; Test Intelligence</h2>
        </div>
        {repository && (
          <span className="font-mono text-xs text-muted">
            {repository.owner}/{repository.name}
          </span>
        )}
      </div>

      {!repository ? (
        <p className="mt-3 text-sm text-muted">
          Select a repository to inspect evidence-based change risk assessments and test plans.
        </p>
      ) : analysesQuery.isLoading ? (
        <p className="mt-3 text-sm text-muted">Loading ChangeLens risk analyses...</p>
      ) : !latestAnalysis ? (
        <p className="mt-3 text-sm text-muted">
          No ChangeLens risk analyses recorded yet for this repository.
        </p>
      ) : (
        <div className="mt-4 grid gap-4 xl:grid-cols-2">
          <RiskBreakdownCard analysis={latestAnalysis} />
          <div className="space-y-4">
            {latestAnalysis.test_plans.length > 0 && (
              <TestPlanViewer testPlan={latestAnalysis.test_plans[0]} />
            )}
            <FindingsPanel findings={latestAnalysis.findings} />
          </div>
        </div>
      )}
    </section>
  );
}
