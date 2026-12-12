"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  CheckCircle2,
  FolderKanban,
  Play,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  TestTube2,
  TrendingUp,
  XCircle,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";
import { formatDateTime } from "@/lib/utils";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import type { HealingEvent, TestRun } from "@/types";

interface OverviewResponse {
  kpis: {
    total_projects: number;
    total_suites: number;
    total_test_cases: number;
    total_executions: number;
    passed_tests: number;
    failed_tests: number;
    healed_tests: number;
    healing_success_rate: number;
  };
  execution_series: Array<{ date: string; executions: number; passed: number; failed: number; healed: number }>;
  healing_series: Array<{ date: string; attempts: number; succeeded: number; success_rate: number }>;
  confidence_distribution: Array<{ range: string; count: number }>;
}

interface DemoModeStatus {
  reachable: boolean;
  demo_url: string;
  mode: string;
  available_modes: string[];
}

export default function OverviewDashboardPage() {
  const { selectedProjectId, projects } = useApp();
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [recentRuns, setRecentRuns] = useState<TestRun[]>([]);
  const [recentEvents, setRecentEvents] = useState<HealingEvent[]>([]);
  const [demoStatus, setDemoStatus] = useState<DemoModeStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [runningDemoMode, setRunningDemoMode] = useState(false);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    const pq = selectedProjectId ? `?project_id=${selectedProjectId}` : "";
    try {
      const [ov, runs, evs, demo] = await Promise.all([
        apiRequest<OverviewResponse>(`/analytics/overview${pq}`),
        apiRequest<TestRun[]>(`/executions${pq ? `${pq}&limit=6` : "?limit=6"}`),
        apiRequest<HealingEvent[]>(`/healing-events${pq ? `${pq}&limit=6` : "?limit=6"}`),
        apiRequest<DemoModeStatus>("/demo/mode").catch(() => null),
      ]);
      setOverview(ov);
      setRecentRuns(runs);
      setRecentEvents(evs);
      setDemoStatus(demo);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  }, [selectedProjectId]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const handleDemoModeChange = async (mode: string) => {
    try {
      const updated = await apiRequest<DemoModeStatus>("/demo/mode", {
        method: "POST",
        body: JSON.stringify({ mode }),
      });
      setDemoStatus(updated);
      toast.success(`Demo app UI switched to '${mode}'`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update demo mode");
    }
  };

  const handleQuickDemoRun = async (mode: "baseline" | "healing") => {
    const targetProject = selectedProjectId || projects[0]?.id;
    if (!targetProject) {
      toast.error("Create a project first");
      return;
    }
    setRunningDemoMode(true);
    try {
      const run = await apiRequest<TestRun>("/executions?sync=true", {
        method: "POST",
        body: JSON.stringify({
          project_id: targetProject,
          mode,
          trigger_source: "manual",
        }),
      });
      toast.success(`Run ${run.run_code} finished with status '${run.status}'`);
      await loadDashboard();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Execution failed");
    } finally {
      setRunningDemoMode(false);
    }
  };

  if (loading && !overview) return <LoadingState message="Loading telemetry & execution analytics..." />;
  if (error) return <ErrorState message={error} onRetry={loadDashboard} />;
  if (!overview) return null;

  const { kpis } = overview;

  const kpiCards = [
    { label: "Total Projects", value: kpis.total_projects, icon: FolderKanban, color: "text-blue-500" },
    { label: "Total Test Suites", value: kpis.total_suites, icon: TestTube2, color: "text-indigo-500" },
    { label: "Total Test Cases", value: kpis.total_test_cases, icon: Activity, color: "text-cyan-500" },
    { label: "Total Executions", value: kpis.total_executions, icon: Play, color: "text-slate-400" },
    { label: "Passed Tests", value: kpis.passed_tests, icon: CheckCircle2, color: "text-emerald-500" },
    { label: "Failed Tests", value: kpis.failed_tests, icon: XCircle, color: "text-red-500" },
    { label: "Healed Tests", value: kpis.healed_tests, icon: Sparkles, color: "text-blue-400" },
    {
      label: "Healing Success Rate",
      value: `${kpis.healing_success_rate}%`,
      icon: TrendingUp,
      color: "text-emerald-400",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Automation Overview</h1>
          <p className="text-xs text-muted-foreground">
            Real-time Playwright execution metrics, DOM fingerprint stability, and self-healing performance.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" size="sm" onClick={loadDashboard}>
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={runningDemoMode}
            onClick={() => handleQuickDemoRun("baseline")}
          >
            <Play className="h-3.5 w-3.5" /> Run Baseline
          </Button>
          <Button size="sm" disabled={runningDemoMode} onClick={() => handleQuickDemoRun("healing")}>
            <Sparkles className="h-3.5 w-3.5" />{" "}
            {runningDemoMode ? "Executing Playwright..." : "Run Healing Mode"}
          </Button>
        </div>
      </div>

      {/* Live Demo App Control Bar (when ShopPulse Demo App is reachable) */}
      {demoStatus?.reachable && (
        <Card className="border-primary/30 bg-primary/5">
          <CardContent className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-0.5">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <span>Live Demo Target App Connected</span>
                <Badge variant="info">{demoStatus.mode}</Badge>
              </div>
              <p className="text-xs text-muted-foreground">
                Mutate the ShopPulse UI DOM at{" "}
                <a
                  href={demoStatus.demo_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-primary underline"
                >
                  {demoStatus.demo_url}
                </a>{" "}
                and trigger Healing Mode to observe real Playwright detection, scoring &amp; recovery.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <Select
                value={demoStatus.mode}
                onChange={(e) => handleDemoModeChange(e.target.value)}
                className="h-8 w-48 text-xs"
              >
                {demoStatus.available_modes.map((m) => (
                  <option key={m} value={m}>
                    DOM Mode: {m}
                  </option>
                ))}
              </Select>
            </div>
          </CardContent>
        </Card>
      )}

      {/* 8 KPI Cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 xl:grid-cols-8">
        {kpiCards.map((item) => {
          const Icon = item.icon;
          return (
            <Card key={item.label}>
              <CardContent className="p-4">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-medium text-muted-foreground">{item.label}</span>
                  <Icon className={`h-4 w-4 ${item.color}`} />
                </div>
                <div className="mt-2 text-2xl font-bold tracking-tight">{item.value}</div>
              </CardContent>
            </Card>
          );
        })}
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* Test Execution Overview */}
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Test Execution Overview</CardTitle>
            <CardDescription>Daily executions, passed, healed, and failed outcomes</CardDescription>
          </CardHeader>
          <CardContent className="h-64">
            {overview.execution_series.length === 0 ? (
              <EmptyState
                title="No execution history yet"
                description="Execute a test suite in Baseline or Healing mode to populate execution telemetry."
              />
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={overview.execution_series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
                  <YAxis tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "hsl(var(--card))",
                      borderColor: "hsl(var(--border))",
                      fontSize: "12px",
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <Line type="monotone" dataKey="executions" name="Executions" stroke="#94a3b8" strokeWidth={2} />
                  <Line type="monotone" dataKey="passed" name="Passed" stroke="#10b981" strokeWidth={2} />
                  <Line type="monotone" dataKey="healed" name="Healed" stroke="#3b82f6" strokeWidth={2} />
                  <Line type="monotone" dataKey="failed" name="Failed" stroke="#ef4444" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        {/* Confidence Distribution */}
        <Card>
          <CardHeader>
            <CardTitle>Confidence Distribution</CardTitle>
            <CardDescription>Similarity scores across healing candidates</CardDescription>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={overview.confidence_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                <XAxis dataKey="range" tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
                <YAxis tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "hsl(var(--card))",
                    borderColor: "hsl(var(--border))",
                    fontSize: "12px",
                  }}
                />
                <Bar dataKey="count" name="Events" fill="#3b82f6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      {/* Healing Performance Over Time */}
      <Card>
        <CardHeader>
          <CardTitle>Healing Performance</CardTitle>
          <CardDescription>Self-healing success rate percentage over time</CardDescription>
        </CardHeader>
        <CardContent className="h-56">
          {overview.healing_series.length === 0 ? (
            <EmptyState
              icon={Sparkles}
              title="No healing attempts recorded"
              description="When a UI locator changes and the engine recovers it, healing success rates appear here."
            />
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={overview.healing_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "hsl(var(--card))",
                    borderColor: "hsl(var(--border))",
                    fontSize: "12px",
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="success_rate"
                  name="Success Rate (%)"
                  stroke="#10b981"
                  fill="#10b98133"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </CardContent>
      </Card>

      {/* Bottom Tables: Recent Executions & Recent Healing Events */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Recent Test Executions</CardTitle>
              <CardDescription>Latest Playwright automation runs</CardDescription>
            </div>
            <Link href="/executions" className="text-xs text-primary hover:underline">
              View all
            </Link>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            {recentRuns.length === 0 ? (
              <EmptyState
                title="No executions yet"
                description="Run a baseline or healing execution to see test run summaries."
              />
            ) : (
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="pb-2 pr-3 font-medium">Run ID</th>
                    <th className="pb-2 pr-3 font-medium">Project</th>
                    <th className="pb-2 pr-3 font-medium">Date</th>
                    <th className="pb-2 pr-2 font-medium">T / P / F / H</th>
                    <th className="pb-2 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {recentRuns.map((run) => (
                    <tr key={run.id} className="hover:bg-accent/50">
                      <td className="py-2.5 pr-3 font-mono font-medium">
                        <Link href={`/executions/${run.id}`} className="text-primary hover:underline">
                          {run.run_code}
                        </Link>
                      </td>
                      <td className="py-2.5 pr-3 truncate max-w-[140px]">
                        {run.project_name || `#${run.project_id}`}
                      </td>
                      <td className="py-2.5 pr-3 text-muted-foreground">{formatDateTime(run.created_at)}</td>
                      <td className="py-2.5 pr-2 font-mono">
                        {run.total_tests}/{run.passed_tests}/{run.failed_tests}/{run.healed_tests}
                      </td>
                      <td className="py-2.5">
                        <Badge variant={statusVariant(run.status)}>{run.status}</Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Recent Healing Events</CardTitle>
              <CardDescription>Latest locator detections and similarity decisions</CardDescription>
            </div>
            <Link href="/healing-events" className="text-xs text-primary hover:underline">
              View all
            </Link>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            {recentEvents.length === 0 ? (
              <EmptyState
                icon={ShieldAlert}
                title="No healing events yet"
                description="Trigger a UI change on a baselined page to inspect similarity scoring & healing."
              />
            ) : (
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="pb-2 pr-3 font-medium">Element</th>
                    <th className="pb-2 pr-3 font-medium">Original → Replacement</th>
                    <th className="pb-2 pr-2 font-medium">Score</th>
                    <th className="pb-2 font-medium">Decision</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {recentEvents.map((ev) => (
                    <tr key={ev.id} className="hover:bg-accent/50">
                      <td className="py-2.5 pr-3 font-medium">
                        <Link href={`/healing-events/${ev.id}`} className="text-primary hover:underline">
                          {ev.element_name}
                        </Link>
                      </td>
                      <td className="py-2.5 pr-3 font-mono text-[11px] max-w-[200px] truncate">
                        {ev.original_locator} → {ev.replacement_locator || "—"}
                      </td>
                      <td className="py-2.5 pr-2 font-mono">{(ev.confidence_score * 100).toFixed(0)}%</td>
                      <td className="py-2.5">
                        <Badge variant={statusVariant(ev.decision)}>{ev.decision}</Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
