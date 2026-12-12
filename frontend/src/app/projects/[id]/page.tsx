"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Play, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api";
import { formatDateTime, formatDuration } from "@/lib/utils";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import type { Project, TestRun, TestSuite } from "@/types";

export default function ProjectDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [project, setProject] = useState<Project | null>(null);
  const [suites, setSuites] = useState<TestSuite[]>([]);
  const [runs, setRuns] = useState<TestRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [p, s, r] = await Promise.all([
        apiRequest<Project>(`/projects/${id}`),
        apiRequest<TestSuite[]>(`/test-suites?project_id=${id}`),
        apiRequest<TestRun[]>(`/executions?project_id=${id}&limit=15`),
      ]);
      setProject(p);
      setSuites(s);
      setRuns(r);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load project");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const executeProject = async (mode: "baseline" | "healing") => {
    try {
      const run = await apiRequest<TestRun>("/executions?sync=true", {
        method: "POST",
        body: JSON.stringify({ project_id: Number(id), mode }),
      });
      toast.success(`Run ${run.run_code} completed (${run.status})`);
      loadData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Execution failed");
    }
  };

  if (loading) return <LoadingState />;
  if (error) return <ErrorState message={error} onRetry={loadData} />;
  if (!project) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <Link href="/projects" className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Projects
          </Link>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight">{project.name}</h1>
            <Badge variant="outline">{project.environment}</Badge>
          </div>
          <p className="text-xs text-muted-foreground">{project.description}</p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => executeProject("baseline")}>
            <Play className="h-3.5 w-3.5" /> Baseline Run
          </Button>
          <Button size="sm" onClick={() => executeProject("healing")}>
            <Sparkles className="h-3.5 w-3.5" /> Healing Run
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Card><CardContent className="p-4"><div className="text-xs text-muted-foreground">Test Suites</div><div className="text-2xl font-bold mt-1">{project.suite_count}</div></CardContent></Card>
        <Card><CardContent className="p-4"><div className="text-xs text-muted-foreground">Test Cases</div><div className="text-2xl font-bold mt-1">{project.test_case_count}</div></CardContent></Card>
        <Card><CardContent className="p-4"><div className="text-xs text-muted-foreground">Executions</div><div className="text-2xl font-bold mt-1">{project.run_count}</div></CardContent></Card>
        <Card><CardContent className="p-4"><div className="text-xs text-muted-foreground">Healed Elements</div><div className="text-2xl font-bold mt-1 text-blue-400">{project.healing_count}</div></CardContent></Card>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Test Suites</CardTitle>
            <CardDescription>Suites configured inside this project</CardDescription>
          </CardHeader>
          <CardContent>
            {suites.length === 0 ? (
              <EmptyState title="No suites" description="Create a test suite in the Test Suites module." />
            ) : (
              <div className="space-y-2">
                {suites.map((s) => (
                  <Link
                    key={s.id}
                    href={`/test-suites/${s.id}`}
                    className="flex items-center justify-between rounded-md border p-3 hover:bg-accent/50"
                  >
                    <div>
                      <div className="text-sm font-medium">{s.name}</div>
                      <div className="text-xs text-muted-foreground">{s.test_cases.length} test cases</div>
                    </div>
                    <Badge variant={s.is_active ? "success" : "outline"}>
                      {s.is_active ? "Active" : "Inactive"}
                    </Badge>
                  </Link>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Execution History</CardTitle>
            <CardDescription>Recent Playwright test runs for this project</CardDescription>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            {runs.length === 0 ? (
              <EmptyState title="No runs yet" description="Execute a baseline or healing run above." />
            ) : (
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    <th className="pb-2 font-medium">Run Code</th>
                    <th className="pb-2 font-medium">Mode</th>
                    <th className="pb-2 font-medium">Duration</th>
                    <th className="pb-2 font-medium">Status</th>
                    <th className="pb-2 font-medium">Date</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {runs.map((r) => (
                    <tr key={r.id}>
                      <td className="py-2 font-mono">
                        <Link href={`/executions/${r.id}`} className="text-primary hover:underline">{r.run_code}</Link>
                      </td>
                      <td className="py-2 capitalize">{r.mode}</td>
                      <td className="py-2">{formatDuration(r.duration_ms)}</td>
                      <td className="py-2"><Badge variant={statusVariant(r.status)}>{r.status}</Badge></td>
                      <td className="py-2 text-muted-foreground">{formatDateTime(r.created_at)}</td>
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
