"use client";

import { CheckCircle2, RotateCcw, Terminal, XCircle } from "lucide-react";

import { cn } from "@/lib/utils";
import type { AgentVerifyResponse } from "@/types/api";

type AgentVerificationPanelProps = {
  run: AgentVerifyResponse | null;
  className?: string;
};

export function AgentVerificationPanel({ run, className }: AgentVerificationPanelProps) {
  return (
    <section
      aria-label="Verified Coding Agent Run"
      className={cn(
        "rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-950",
        className
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3 dark:border-slate-800">
        <div className="flex items-center gap-2">
          <Terminal className="h-4 w-4 text-indigo-500" aria-hidden="true" />
          <h3 className="text-base font-semibold text-slate-900 dark:text-slate-100">
            Verified Coding Agent
          </h3>
        </div>
        {run && (
          <span
            className={cn(
              "inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium capitalize",
              run.final_state === "completed"
                ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                : "bg-rose-500/15 text-rose-700 dark:text-rose-300"
            )}
          >
            {run.final_state === "completed" ? (
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {run.final_state} ({run.attempts}/{run.max_attempts} attempts)
          </span>
        )}
      </div>

      {!run ? (
        <p className="mt-4 text-sm text-slate-500 dark:text-slate-400">
          No agent patch verification run executed yet.
        </p>
      ) : (
        <div className="mt-4 space-y-4">
          {run.state_history.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 text-xs">
              {run.state_history.map((st, idx) => (
                <span
                  key={`${st}-${idx}`}
                  className="rounded bg-slate-100 px-2 py-0.5 font-mono text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                >
                  {st}
                </span>
              ))}
            </div>
          )}

          {run.verification && (
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900">
                <div className="text-slate-500 dark:text-slate-400">AST Syntax Check</div>
                <div className="mt-1 font-semibold text-slate-900 dark:text-slate-100">
                  {run.verification.syntax_valid ? "Valid" : "Syntax Error"}
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900">
                <div className="text-slate-500 dark:text-slate-400">Sandbox Test Suite</div>
                <div className="mt-1 font-semibold text-slate-900 dark:text-slate-100">
                  {run.verification.tests_passed ? "Passed" : "Failed"}
                </div>
              </div>
            </div>
          )}

          {run.failure_reason && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-800 dark:text-rose-200"
            >
              <RotateCcw className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{run.failure_reason}</span>
            </div>
          )}

          {run.tool_calls.length > 0 && (
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                Sandboxed Tool Calls ({run.tool_calls.length})
              </h4>
              <ul className="mt-2 space-y-1.5 text-xs">
                {run.tool_calls.map((tc, idx) => (
                  <li
                    key={idx}
                    className="flex items-center justify-between rounded border border-slate-100 px-2.5 py-1.5 dark:border-slate-800"
                  >
                    <span className="font-mono text-slate-800 dark:text-slate-200">
                      {tc.tool_name}
                    </span>
                    <span
                      className={
                        tc.succeeded
                          ? "text-emerald-600 dark:text-emerald-400"
                          : "text-rose-600 dark:text-rose-400"
                      }
                    >
                      {tc.succeeded ? "ok" : tc.error ?? "failed"}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
