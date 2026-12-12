"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, FileText } from "lucide-react";
import { toast } from "sonner";
import { apiRequest, artifactUrl } from "@/lib/api";
import { formatDateTime, formatDuration } from "@/lib/utils";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState, LoadingState } from "@/components/ui/states";
import type { ReportItem, TestRun } from "@/types";

export default function ExecutionDetailPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [run, setRun] = useState<TestRun | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);

  const loadRun = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiRequest<TestRun>(`/executions/${id}`);
      setRun(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load execution");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadRun();
  }, [loadRun]);

  const handleGenerateReport = async (fmt: "html" | "json" | "pdf") => {
    if (!run) return;
    setGenerating(true);
    try {
      await apiRequest<ReportItem>("/reports/generate", {
        method: "POST",
        body: JSON.stringify({ run_id: run.id, format: fmt }),
      });
      toast.success(`${fmt.toUpperCase()} report generated`);
      router.push("/reports");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Report generation failed");
    } finally {
      setGenerating(false);
    }
  };

  if (loading) return <LoadingState />;
  if (error) return <ErrorState message={error} onRetry={loadRun} />;
  if (!run) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <Link href="/executions" className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Executions
          </Link>
          <div className="flex items-center gap-2.5 mt-1">
            <h1 className="text-2xl font-bold font-mono">{run.run_code}</h1>
            <Badge variant={statusVariant(run.status)}>{run.status}</Badge>
            <Badge variant="outline">{run.mode}</Badge>
          </div>
          <p className="text-xs text-muted-foreground mt-0.5">
            {run.project_name} · Browser: {run.browser} · Duration: {formatDuration(run.duration_ms)} · {formatDateTime(run.created_at)}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {(["html", "json", "pdf"] as const).map((fmt) => (
            <Button
              key={fmt}
              variant="outline"
              size="sm"
              disabled={generating}
              onClick={() => handleGenerateReport(fmt)}
            >
              <FileText className="h-3.5 w-3.5" /> Export {fmt.toUpperCase()}
            </Button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Card><CardContent className="p-4"><div className="text-xs text-muted-foreground">Total Tests</div><div className="text-2xl font-bold mt-1">{run.total_tests}</div></CardContent></Card>
        <Card><CardContent className="p-4"><div className="text-xs text-muted-foreground">Passed</div><div className="text-2xl font-bold mt-1 text-emerald-500">{run.passed_tests}</div></CardContent></Card>
        <Card><CardContent className="p-4"><div className="text-xs text-muted-foreground">Healed</div><div className="text-2xl font-bold mt-1 text-blue-400">{run.healed_tests}</div></CardContent></Card>
        <Card><CardContent className="p-4"><div className="text-xs text-muted-foreground">Failed</div><div className="text-2xl font-bold mt-1 text-red-500">{run.failed_tests}</div></CardContent></Card>
      </div>

      {/* Per-case results */}
      <Card>
        <CardHeader>
          <CardTitle>Test Case Results</CardTitle>
          <CardDescription>Per-case execution logs, classifications, and captured screenshots</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {run.results.map((res) => (
            <div key={res.id} className="rounded-lg border p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-sm">{res.test_case_name || `Case #${res.test_case_id}`}</span>
                  <Badge variant={statusVariant(res.status)}>{res.status}</Badge>
                  {res.failure_classification && (
                    <Badge variant="outline">{res.failure_classification}</Badge>
                  )}
                </div>
                <span className="text-xs text-muted-foreground">{formatDuration(res.duration_ms)}</span>
              </div>

              {res.error_message && (
                <div className="rounded-md bg-destructive/10 border border-destructive/30 p-2.5 text-xs text-destructive font-mono">
                  {res.error_message}
                </div>
              )}

              {res.logs && (
                <pre className="max-h-52 overflow-auto rounded-md bg-slate-950 p-3 font-mono text-[11px] text-slate-200 whitespace-pre-wrap">
                  {res.logs}
                </pre>
              )}

              {res.screenshot_url && (
                <div>
                  <div className="text-xs font-medium text-muted-foreground mb-1.5">Captured Screenshot</div>
                  <img
                    src={artifactUrl(res.screenshot_url) || ""}
                    alt="Execution screenshot"
                    className="max-h-56 rounded-md border object-contain"
                  />
                </div>
              )}
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
