"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2, Play } from "lucide-react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { useAnalyzeChangeMutation } from "@/lib/changelens-hooks";
import type { ChangeAnalysis, SelectionMode } from "@/types/api";

const analyzeSchema = z.object({
  base_sha: z.string().min(4).max(64),
  head_sha: z.string().min(4).max(64),
  selection_mode: z.enum(["fast_feedback", "balanced", "full_regression"]),
  diff_text: z.string().min(10, "Unified diff text is required")
});

type AnalyzeFormValues = z.infer<typeof analyzeSchema>;

type AnalyzeChangeFormProps = {
  repositoryId: string;
  onSuccess?: (analysis: ChangeAnalysis) => void;
};

export function AnalyzeChangeForm({ repositoryId, onSuccess }: AnalyzeChangeFormProps) {
  const mutation = useAnalyzeChangeMutation();
  const form = useForm<AnalyzeFormValues>({
    resolver: zodResolver(analyzeSchema),
    defaultValues: {
      base_sha: "HEAD~1",
      head_sha: "HEAD",
      selection_mode: "balanced",
      diff_text: ""
    }
  });

  const handleSubmit = form.handleSubmit(async (values) => {
    const created = await mutation.mutateAsync({
      repository_id: repositoryId,
      base_sha: values.base_sha,
      head_sha: values.head_sha,
      selection_mode: values.selection_mode as SelectionMode,
      diff_text: values.diff_text
    });
    form.reset({ ...values, diff_text: "" });
    onSuccess?.(created);
  });

  return (
    <form
      onSubmit={handleSubmit}
      className="space-y-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-900/60"
    >
      <div className="grid gap-3 sm:grid-cols-3">
        <label className="text-xs font-medium text-slate-600 dark:text-slate-300">
          Base SHA
          <input
            className="mt-1 h-9 w-full rounded-md border border-slate-300 bg-white px-2.5 font-mono text-xs text-slate-900 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            {...form.register("base_sha")}
          />
        </label>
        <label className="text-xs font-medium text-slate-600 dark:text-slate-300">
          Head SHA
          <input
            className="mt-1 h-9 w-full rounded-md border border-slate-300 bg-white px-2.5 font-mono text-xs text-slate-900 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            {...form.register("head_sha")}
          />
        </label>
        <label className="text-xs font-medium text-slate-600 dark:text-slate-300">
          Test Selection Mode
          <select
            className="mt-1 h-9 w-full rounded-md border border-slate-300 bg-white px-2.5 text-xs text-slate-900 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
            {...form.register("selection_mode")}
          >
            <option value="fast_feedback">Fast Feedback (≤ 5 min)</option>
            <option value="balanced">Balanced (≤ 15 min)</option>
            <option value="full_regression">Full Regression</option>
          </select>
        </label>
      </div>

      <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
        Unified Diff
        <textarea
          rows={4}
          placeholder="diff --git a/app.py b/app.py..."
          className="mt-1 w-full rounded-md border border-slate-300 bg-white p-2.5 font-mono text-xs text-slate-900 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-100"
          {...form.register("diff_text")}
        />
      </label>

      {form.formState.errors.diff_text && (
        <p className="text-xs text-rose-600 dark:text-rose-400">
          {form.formState.errors.diff_text.message}
        </p>
      )}

      {mutation.isError && (
        <p role="alert" className="text-xs text-rose-600 dark:text-rose-400">
          {mutation.error instanceof Error ? mutation.error.message : "Analysis failed"}
        </p>
      )}

      <div className="flex justify-end">
        <button
          type="submit"
          disabled={mutation.isPending}
          className="inline-flex items-center gap-1.5 rounded-md bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white transition hover:bg-indigo-500 disabled:opacity-60"
        >
          {mutation.isPending ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          ) : (
            <Play className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          Run Risk Analysis
        </button>
      </div>
    </form>
  );
}
