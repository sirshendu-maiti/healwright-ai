"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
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
import { BarChart3 } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import type { TestSuite } from "@/types";

interface HealingAnalyticsResponse {
  avg_confidence_score: number;
  total_healing_attempts: number;
  false_positives_detected: number;
  escalated_ambiguous: number;
  most_healed_elements: Array<{ element_name: string; count: number }>;
  failed_locator_frequency: Array<{ locator: string; count: number }>;
  unhealed_failure_analysis: Array<{ reason: string; count: number }>;
  project_performance: Array<{ project_id: number; project_name: string; attempts: number; healed: number; success_rate: number }>;
  stability_trends: Array<{ run_code: string; date: string; pass_rate: number; raw_pass_rate: number; duration_ms: number }>;
}

export default function AnalyticsPage() {
  const { selectedProjectId } = useApp();
  const [data, setData] = useState<HealingAnalyticsResponse | null>(null);
  const [suites, setSuites] = useState<TestSuite[]>([]);
  const [suiteId, setSuiteId] = useState("");
  const [status, setStatus] = useState("");
  const [days, setDays] = useState("30");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ days });
      if (selectedProjectId) params.set("project_id", String(selectedProjectId));
      if (suiteId) params.set("suite_id", suiteId);
      if (status) params.set("status", status);

      const [analytics, suiteList] = await Promise.all([
        apiRequest<HealingAnalyticsResponse>(`/analytics/healing?${params.toString()}`),
        apiRequest<TestSuite[]>(selectedProjectId ? `/test-suites?project_id=${selectedProjectId}` : "/test-suites"),
      ]);
      setData(analytics);
      setSuites(suiteList);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load analytics");
    } finally {
      setLoading(false);
    }
  }, [selectedProjectId, suiteId, status, days]);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Analytics &amp; Reliability</h1>
          <p className="text-xs text-muted-foreground">
            Deep metrics derived from persisted SQLite runs, stability trends, and false-positive tracking.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Select value={days} onChange={(e) => setDays(e.target.value)} className="w-36">
            <option value="7">Last 7 days</option>
            <option value="30">Last 30 days</option>
            <option value="90">Last 90 days</option>
          </Select>
          <Select value={suiteId} onChange={(e) => setSuiteId(e.target.value)} className="w-44">
            <option value="">All Suites</option>
            {suites.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </Select>
          <Select value={status} onChange={(e) => setStatus(e.target.value)} className="w-36">
            <option value="">All Statuses</option>
            <option value="passed">Passed</option>
            <option value="healed">Healed</option>
            <option value="failed">Failed</option>
          </Select>
        </div>
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadAnalytics} />
      ) : !data ? null : (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <Card><CardContent className="p-4"><div className="text-xs text-muted-foreground">Avg Confidence</div><div className="text-2xl font-bold mt-1">{(data.avg_confidence_score * 100).toFixed(1)}%</div></CardContent></Card>
            <Card><CardContent className="p-4"><div className="text-xs text-muted-foreground">Healing Attempts</div><div className="text-2xl font-bold mt-1">{data.total_healing_attempts}</div></CardContent></Card>
            <Card><CardContent className="p-4"><div className="text-xs text-muted-foreground">Ambiguous Escalations</div><div className="text-2xl font-bold mt-1 text-amber-400">{data.escalated_ambiguous}</div></CardContent></Card>
            <Card><CardContent className="p-4"><div className="text-xs text-muted-foreground">False Positives</div><div className="text-2xl font-bold mt-1 text-red-400">{data.false_positives_detected}</div></CardContent></Card>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Test Stability Trends</CardTitle>
                <CardDescription>Effective pass rate (including healed) vs raw pass rate</CardDescription>
              </CardHeader>
              <CardContent className="h-64">
                {data.stability_trends.length === 0 ? (
                  <EmptyState icon={BarChart3} title="No run data" description="Run tests to observe stability trends." />
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={data.stability_trends}>
                      <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                      <XAxis dataKey="run_code" tick={{ fontSize: 10 }} stroke="hsl(var(--muted-foreground))" />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
                      <Tooltip contentStyle={{ backgroundColor: "hsl(var(--card))", borderColor: "hsl(var(--border))", fontSize: "12px" }} />
                      <Legend wrapperStyle={{ fontSize: "12px" }} />
                      <Line type="monotone" dataKey="pass_rate" name="Effective Pass %" stroke="#10b981" strokeWidth={2} />
                      <Line type="monotone" dataKey="raw_pass_rate" name="Raw Pass %" stroke="#94a3b8" strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Execution Duration (ms)</CardTitle>
                <CardDescription>End-to-end Playwright runtime per run</CardDescription>
              </CardHeader>
              <CardContent className="h-64">
                {data.stability_trends.length === 0 ? (
                  <EmptyState icon={BarChart3} title="No duration data" description="Execute runs to track execution duration." />
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={data.stability_trends}>
                      <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                      <XAxis dataKey="run_code" tick={{ fontSize: 10 }} stroke="hsl(var(--muted-foreground))" />
                      <YAxis tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
                      <Tooltip contentStyle={{ backgroundColor: "hsl(var(--card))", borderColor: "hsl(var(--border))", fontSize: "12px" }} />
                      <Bar dataKey="duration_ms" name="Duration (ms)" fill="#6366f1" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <Card>
              <CardHeader>
                <CardTitle>Most Frequently Healed</CardTitle>
                <CardDescription>Top elements repaired automatically</CardDescription>
              </CardHeader>
              <CardContent>
                {data.most_healed_elements.length === 0 ? (
                  <p className="text-xs text-muted-foreground">No elements healed yet.</p>
                ) : (
                  <div className="space-y-2 text-xs">
                    {data.most_healed_elements.map((item) => (
                      <div key={item.element_name} className="flex justify-between border-b pb-1.5">
                        <span className="font-medium truncate">{item.element_name}</span>
                        <span className="font-mono font-semibold text-blue-400">{item.count}</span>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Failed Locator Frequency</CardTitle>
                <CardDescription>Selectors that broke most often</CardDescription>
              </CardHeader>
              <CardContent>
                {data.failed_locator_frequency.length === 0 ? (
                  <p className="text-xs text-muted-foreground">No failed locators recorded.</p>
                ) : (
                  <div className="space-y-2 text-xs">
                    {data.failed_locator_frequency.map((item) => (
                      <div key={item.locator} className="flex justify-between border-b pb-1.5 gap-2">
                        <code className="truncate">{item.locator}</code>
                        <span className="font-mono font-semibold">{item.count}</span>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Unhealed Failure Analysis</CardTitle>
                <CardDescription>Genuine failures, disabled controls &amp; rejections</CardDescription>
              </CardHeader>
              <CardContent>
                {data.unhealed_failure_analysis.length === 0 ? (
                  <p className="text-xs text-muted-foreground">No unhealed failures recorded.</p>
                ) : (
                  <div className="space-y-2 text-xs">
                    {data.unhealed_failure_analysis.map((item) => (
                      <div key={item.reason} className="flex justify-between border-b pb-1.5 gap-2">
                        <span className="font-mono">{item.reason}</span>
                        <span className="font-mono font-semibold text-red-400">{item.count}</span>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
