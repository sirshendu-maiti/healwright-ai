"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Play, Plus, RefreshCw, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";
import { formatDateTime, formatDuration } from "@/lib/utils";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Modal } from "@/components/ui/dialog";
import { Select } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import type { TestRun, TestSuite } from "@/types";

export default function ExecutionsPage() {
  const { projects, selectedProjectId } = useApp();
  const [runs, setRuns] = useState<TestRun[]>([]);
  const [suites, setSuites] = useState<TestSuite[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [modeFilter, setModeFilter] = useState("");
  const [triggerOpen, setTriggerOpen] = useState(false);

  const [runProjectId, setRunProjectId] = useState<number>(selectedProjectId || projects[0]?.id || 1);
  const [runSuiteId, setRunSuiteId] = useState<string>("");
  const [runMode, setRunMode] = useState<"baseline" | "healing">("healing");
  const [runBrowser, setRunBrowser] = useState<"chromium" | "firefox" | "webkit">("chromium");
  const [running, setRunning] = useState(false);

  const loadRuns = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (selectedProjectId) params.set("project_id", String(selectedProjectId));
      if (statusFilter) params.set("status", statusFilter);
      if (modeFilter) params.set("mode", modeFilter);
      const q = params.toString() ? `?${params.toString()}` : "";
      const [rList, sList] = await Promise.all([
        apiRequest<TestRun[]>(`/executions${q}`),
        apiRequest<TestSuite[]>("/test-suites"),
      ]);
      setRuns(rList);
      setSuites(sList);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load executions");
    } finally {
      setLoading(false);
    }
  }, [selectedProjectId, statusFilter, modeFilter]);

  useEffect(() => {
    loadRuns();
  }, [loadRuns]);

  const handleTriggerRun = async (e: React.FormEvent) => {
    e.preventDefault();
    setRunning(true);
    try {
      const run = await apiRequest<TestRun>("/executions?sync=true", {
        method: "POST",
        body: JSON.stringify({
          project_id: runProjectId,
          suite_id: runSuiteId ? Number(runSuiteId) : null,
          mode: runMode,
          browser: runBrowser,
          trigger_source: "manual",
        }),
      });
      toast.success(`Run ${run.run_code} completed (${run.status})`);
      setTriggerOpen(false);
      loadRuns();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Execution failed");
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Test Executions</h1>
          <p className="text-xs text-muted-foreground">
            Monitor live and historical Playwright executions across baseline and self-healing runs.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={loadRuns}>
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </Button>
          <Button size="sm" onClick={() => setTriggerOpen(true)}>
            <Plus className="h-4 w-4" /> Trigger Execution
          </Button>
        </div>
      </div>

      <div className="flex flex-wrap gap-3">
        <Select value={modeFilter} onChange={(e) => setModeFilter(e.target.value)} className="w-40">
          <option value="">All Modes</option>
          <option value="baseline">Baseline</option>
          <option value="healing">Healing</option>
        </Select>
        <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="w-40">
          <option value="">All Statuses</option>
          <option value="passed">Passed</option>
          <option value="healed">Healed</option>
          <option value="failed">Failed</option>
          <option value="running">Running</option>
        </Select>
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadRuns} />
      ) : runs.length === 0 ? (
        <EmptyState
          icon={Play}
          title="No test executions found"
          description="Trigger a Playwright test execution in Baseline or Healing mode."
          action={<Button size="sm" onClick={() => setTriggerOpen(true)}>Trigger Execution</Button>}
        />
      ) : (
        <Card>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b bg-muted/40 text-left text-muted-foreground">
                  <th className="p-3 font-medium">Run ID</th>
                  <th className="p-3 font-medium">Project / Suite</th>
                  <th className="p-3 font-medium">Mode</th>
                  <th className="p-3 font-medium">Browser</th>
                  <th className="p-3 font-medium">Total</th>
                  <th className="p-3 font-medium">Passed</th>
                  <th className="p-3 font-medium">Healed</th>
                  <th className="p-3 font-medium">Failed</th>
                  <th className="p-3 font-medium">Duration</th>
                  <th className="p-3 font-medium">Status</th>
                  <th className="p-3 font-medium">Executed</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {runs.map((run) => (
                  <tr key={run.id} className="hover:bg-accent/50">
                    <td className="p-3 font-mono font-semibold">
                      <Link href={`/executions/${run.id}`} className="text-primary hover:underline">
                        {run.run_code}
                      </Link>
                    </td>
                    <td className="p-3">
                      <div className="font-medium">{run.project_name || `Project #${run.project_id}`}</div>
                      <div className="text-[11px] text-muted-foreground">{run.suite_name || "All Suites"}</div>
                    </td>
                    <td className="p-3 capitalize">{run.mode}</td>
                    <td className="p-3 capitalize">{run.browser}</td>
                    <td className="p-3 font-mono">{run.total_tests}</td>
                    <td className="p-3 font-mono text-emerald-500">{run.passed_tests}</td>
                    <td className="p-3 font-mono text-blue-400">{run.healed_tests}</td>
                    <td className="p-3 font-mono text-red-500">{run.failed_tests}</td>
                    <td className="p-3">{formatDuration(run.duration_ms)}</td>
                    <td className="p-3">
                      <Badge variant={statusVariant(run.status)}>{run.status}</Badge>
                    </td>
                    <td className="p-3 text-muted-foreground">{formatDateTime(run.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      <Modal open={triggerOpen} onClose={() => setTriggerOpen(false)} title="Launch Playwright Execution">
        <form onSubmit={handleTriggerRun} className="space-y-4">
          <div className="space-y-1">
            <label className="text-xs font-medium">Project</label>
            <Select value={String(runProjectId)} onChange={(e) => setRunProjectId(Number(e.target.value))}>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </Select>
          </div>
          <div className="space-y-1">
            <label className="text-xs font-medium">Test Suite (optional)</label>
            <Select value={runSuiteId} onChange={(e) => setRunSuiteId(e.target.value)}>
              <option value="">All enabled project tests</option>
              {suites
                .filter((s) => s.project_id === runProjectId)
                .map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
            </Select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1">
              <label className="text-xs font-medium">Execution Mode</label>
              <Select value={runMode} onChange={(e) => setRunMode(e.target.value as "baseline" | "healing")}>
                <option value="baseline">Baseline (Record Fingerprints)</option>
                <option value="healing">Healing (Detect &amp; Repair)</option>
              </Select>
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium">Browser</label>
              <Select value={runBrowser} onChange={(e) => setRunBrowser(e.target.value as "chromium" | "firefox" | "webkit")}>
                <option value="chromium">Chromium</option>
                <option value="firefox">Firefox</option>
                <option value="webkit">WebKit</option>
              </Select>
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setTriggerOpen(false)}>Cancel</Button>
            <Button type="submit" disabled={running}>
              <Sparkles className="h-3.5 w-3.5" /> {running ? "Executing..." : "Run Now"}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
