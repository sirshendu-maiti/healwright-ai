"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Play, Plus, Search, Sparkles, TestTube2, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";
import { formatDateTime } from "@/lib/utils";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Modal } from "@/components/ui/dialog";
import { Input, Select, Textarea } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import type { Application, TestRun, TestSuite } from "@/types";

export default function TestSuitesPage() {
  const { projects, selectedProjectId } = useApp();
  const [suites, setSuites] = useState<TestSuite[]>([]);
  const [apps, setApps] = useState<Application[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [executingId, setExecutingId] = useState<number | null>(null);

  const [newProjectId, setNewProjectId] = useState<number>(selectedProjectId || projects[0]?.id || 1);
  const [newAppId, setNewAppId] = useState<string>("");
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newTags, setNewTags] = useState("smoke, regression");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (selectedProjectId) params.set("project_id", String(selectedProjectId));
      if (search) params.set("search", search);
      const q = params.toString() ? `?${params.toString()}` : "";
      const [sList, aList] = await Promise.all([
        apiRequest<TestSuite[]>(`/test-suites${q}`),
        apiRequest<Application[]>(selectedProjectId ? `/applications?project_id=${selectedProjectId}` : "/applications"),
      ]);
      setSuites(sList);
      setApps(aList);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load test suites");
    } finally {
      setLoading(false);
    }
  }, [selectedProjectId, search]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) {
      toast.error("Suite name is required");
      return;
    }
    try {
      await apiRequest("/test-suites", {
        method: "POST",
        body: JSON.stringify({
          project_id: newProjectId,
          application_id: newAppId ? Number(newAppId) : null,
          name: newName,
          description: newDesc,
          tags: newTags.split(",").map((t) => t.trim()).filter(Boolean),
          is_active: true,
        }),
      });
      toast.success("Test suite created");
      setModalOpen(false);
      setNewName("");
      setNewDesc("");
      loadData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Create failed");
    }
  };

  const handleExecuteSuite = async (suiteId: number, mode: "baseline" | "healing") => {
    setExecutingId(suiteId);
    try {
      const run = await apiRequest<TestRun>(`/test-suites/${suiteId}/execute?mode=${mode}&sync=true`, {
        method: "POST",
      });
      toast.success(`Suite run ${run.run_code} finished: ${run.status}`);
      loadData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Suite execution failed");
    } finally {
      setExecutingId(null);
    }
  };

  const handleDelete = async (suiteId: number) => {
    if (!confirm("Delete this test suite and all its test cases?")) return;
    try {
      await apiRequest(`/test-suites/${suiteId}`, { method: "DELETE" });
      toast.success("Test suite deleted");
      loadData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Delete failed");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Test Suites</h1>
          <p className="text-xs text-muted-foreground">
            Organize Playwright Python test cases, record baseline DOM fingerprints, and run self-healing suites.
          </p>
        </div>
        <Button size="sm" onClick={() => setModalOpen(true)}>
          <Plus className="h-4 w-4" /> New Test Suite
        </Button>
      </div>

      <div className="relative max-w-md">
        <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder="Search test suites..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="pl-9"
        />
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadData} />
      ) : suites.length === 0 ? (
        <EmptyState
          icon={TestTube2}
          title="No test suites found"
          description="Create a test suite to organize and execute Playwright Python test scripts."
          action={<Button size="sm" onClick={() => setModalOpen(true)}>Create Suite</Button>}
        />
      ) : (
        <div className="space-y-4">
          {suites.map((suite) => (
            <Card key={suite.id}>
              <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <Link href={`/test-suites/${suite.id}`} className="hover:underline">
                      <CardTitle>{suite.name}</CardTitle>
                    </Link>
                    {suite.tags.map((tag) => (
                      <Badge key={tag} variant="outline">{tag}</Badge>
                    ))}
                  </div>
                  <CardDescription className="mt-1">
                    {suite.description || "No description"} · {suite.test_cases.length} test case(s) · Updated {formatDateTime(suite.updated_at)}
                  </CardDescription>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={executingId === suite.id}
                    onClick={() => handleExecuteSuite(suite.id, "baseline")}
                  >
                    <Play className="h-3.5 w-3.5" /> Baseline Mode
                  </Button>
                  <Button
                    size="sm"
                    disabled={executingId === suite.id}
                    onClick={() => handleExecuteSuite(suite.id, "healing")}
                  >
                    <Sparkles className="h-3.5 w-3.5" />{" "}
                    {executingId === suite.id ? "Running..." : "Healing Mode"}
                  </Button>
                  <Link href={`/test-suites/${suite.id}`}>
                    <Button variant="secondary" size="sm">Manage Cases</Button>
                  </Link>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="text-destructive"
                    onClick={() => handleDelete(suite.id)}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </CardHeader>
              {suite.test_cases.length > 0 && (
                <CardContent className="overflow-x-auto pt-0">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b text-left text-muted-foreground">
                        <th className="pb-2 font-medium">Test Case</th>
                        <th className="pb-2 font-medium">Script</th>
                        <th className="pb-2 font-medium">Enabled</th>
                        <th className="pb-2 font-medium">Last Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y">
                      {suite.test_cases.map((tc) => (
                        <tr key={tc.id}>
                          <td className="py-2 font-medium">{tc.name}</td>
                          <td className="py-2 font-mono text-[11px] text-muted-foreground">{tc.script_path}</td>
                          <td className="py-2">{tc.is_enabled ? "Yes" : "Disabled"}</td>
                          <td className="py-2">
                            <Badge variant={statusVariant(tc.execution_status)}>{tc.execution_status}</Badge>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </CardContent>
              )}
            </Card>
          ))}
        </div>
      )}

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Create Test Suite">
        <form onSubmit={handleCreate} className="space-y-4">
          <div className="space-y-1">
            <label className="text-xs font-medium">Project</label>
            <Select
              value={String(newProjectId)}
              onChange={(e) => setNewProjectId(Number(e.target.value))}
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </Select>
          </div>
          <div className="space-y-1">
            <label className="text-xs font-medium">Target Application (optional)</label>
            <Select value={newAppId} onChange={(e) => setNewAppId(e.target.value)}>
              <option value="">Use project default URL</option>
              {apps.map((a) => (
                <option key={a.id} value={a.id}>{a.name} ({a.base_url})</option>
              ))}
            </Select>
          </div>
          <div className="space-y-1">
            <label className="text-xs font-medium">Suite Name</label>
            <Input value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="Checkout & Auth Regression" />
          </div>
          <div className="space-y-1">
            <label className="text-xs font-medium">Description</label>
            <Textarea value={newDesc} onChange={(e) => setNewDesc(e.target.value)} />
          </div>
          <div className="space-y-1">
            <label className="text-xs font-medium">Tags (comma-separated)</label>
            <Input value={newTags} onChange={(e) => setNewTags(e.target.value)} />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button type="submit">Create Suite</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
