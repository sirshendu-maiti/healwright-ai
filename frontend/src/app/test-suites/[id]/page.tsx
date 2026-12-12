"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Code2, Play, Plus, Save, Sparkles, Trash2, Upload } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Modal } from "@/components/ui/dialog";
import { Input, Textarea } from "@/components/ui/input";
import { PythonEditor } from "@/components/ui/python-editor";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import type { TestCase, TestRun, TestSuite } from "@/types";

const DEFAULT_SCRIPT = `def run_test(page, base_url):
    """Playwright self-healing test script."""
    page.goto(base_url, wait_until="domcontentloaded")
    page.fill("#username-input", "qa_user", element_name="Username Field")
    page.click("#login-btn", element_name="Login Button")
    assert "Authenticated" in page.inner_text("#status-banner", element_name="Status Banner")
`;

export default function TestSuiteDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [suite, setSuite] = useState<TestSuite | null>(null);
  const [selectedCase, setSelectedCase] = useState<TestCase | null>(null);
  const [editorScript, setEditorScript] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [runningId, setRunningId] = useState<number | null>(null);

  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newExpected, setNewExpected] = useState("");
  const [newScript, setNewScript] = useState(DEFAULT_SCRIPT);

  const loadSuite = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiRequest<TestSuite>(`/test-suites/${id}`);
      setSuite(data);
      if (data.test_cases.length > 0) {
        const match = selectedCase
          ? data.test_cases.find((c) => c.id === selectedCase.id) || data.test_cases[0]
          : data.test_cases[0];
        setSelectedCase(match);
        setEditorScript(match.script_content);
      } else {
        setSelectedCase(null);
        setEditorScript("");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load test suite");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadSuite();
  }, [loadSuite]);

  const handleSelectCase = (tc: TestCase) => {
    setSelectedCase(tc);
    setEditorScript(tc.script_content);
  };

  const handleSaveScript = async () => {
    if (!selectedCase) return;
    try {
      const updated = await apiRequest<TestCase>(`/test-cases/${selectedCase.id}`, {
        method: "PUT",
        body: JSON.stringify({ script_content: editorScript }),
      });
      toast.success("Playwright test script saved & AST-validated");
      setSelectedCase(updated);
      loadSuite();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Script validation failed");
    }
  };

  const handleToggleEnabled = async (tc: TestCase) => {
    try {
      await apiRequest(`/test-cases/${tc.id}`, {
        method: "PUT",
        body: JSON.stringify({ is_enabled: !tc.is_enabled }),
      });
      toast.success(tc.is_enabled ? "Test case disabled" : "Test case enabled");
      loadSuite();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Update failed");
    }
  };

  const handleRunCase = async (tcId: number, mode: "baseline" | "healing") => {
    setRunningId(tcId);
    try {
      const run = await apiRequest<TestRun>(`/test-cases/${tcId}/execute?mode=${mode}&sync=true`, {
        method: "POST",
      });
      toast.success(`Execution ${run.run_code}: ${run.status}`);
      loadSuite();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Execution failed");
    } finally {
      setRunningId(null);
    }
  };

  const handleRunSuite = async (mode: "baseline" | "healing") => {
    if (!suite) return;
    setRunningId(-1);
    try {
      const run = await apiRequest<TestRun>(`/test-suites/${suite.id}/execute?mode=${mode}&sync=true`, {
        method: "POST",
      });
      toast.success(`Suite run ${run.run_code}: ${run.status}`);
      loadSuite();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Suite execution failed");
    } finally {
      setRunningId(null);
    }
  };

  const handleCreateCase = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!suite || !newName.trim()) return;
    try {
      await apiRequest("/test-cases", {
        method: "POST",
        body: JSON.stringify({
          project_id: suite.project_id,
          suite_id: suite.id,
          name: newName,
          description: newDesc,
          expected_result: newExpected,
          script_content: newScript,
          is_enabled: true,
        }),
      });
      toast.success("Test case added");
      setCreateOpen(false);
      setNewName("");
      setNewDesc("");
      setNewExpected("");
      setNewScript(DEFAULT_SCRIPT);
      loadSuite();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create test case");
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !suite) return;
    const form = new FormData();
    form.append("project_id", String(suite.project_id));
    form.append("suite_id", String(suite.id));
    form.append("name", file.name.replace(/\.py$/i, ""));
    form.append("file", file);
    try {
      await apiRequest("/test-cases/upload", { method: "POST", body: form });
      toast.success(`Uploaded ${file.name}`);
      loadSuite();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Upload failed");
    } finally {
      e.target.value = "";
    }
  };

  const handleDeleteCase = async (tcId: number) => {
    if (!confirm("Delete this test case?")) return;
    try {
      await apiRequest(`/test-cases/${tcId}`, { method: "DELETE" });
      toast.success("Test case deleted");
      loadSuite();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Delete failed");
    }
  };

  if (loading) return <LoadingState />;
  if (error) return <ErrorState message={error} onRetry={loadSuite} />;
  if (!suite) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <Link href="/test-suites" className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Test Suites
          </Link>
          <h1 className="text-2xl font-bold tracking-tight mt-1">{suite.name}</h1>
          <p className="text-xs text-muted-foreground">{suite.description}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-medium hover:bg-accent">
            <Upload className="h-3.5 w-3.5" /> Upload .py Script
            <input type="file" accept=".py" className="hidden" onChange={handleFileUpload} />
          </label>
          <Button variant="outline" size="sm" onClick={() => setCreateOpen(true)}>
            <Plus className="h-3.5 w-3.5" /> Add Test Case
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={runningId !== null}
            onClick={() => handleRunSuite("baseline")}
          >
            <Play className="h-3.5 w-3.5" /> Run Suite (Baseline)
          </Button>
          <Button size="sm" disabled={runningId !== null} onClick={() => handleRunSuite("healing")}>
            <Sparkles className="h-3.5 w-3.5" /> Run Suite (Healing)
          </Button>
        </div>
      </div>

      {suite.test_cases.length === 0 ? (
        <EmptyState
          icon={Code2}
          title="No test cases in this suite"
          description="Add a Python Playwright test case or upload a .py script defining run_test(page, base_url)."
          action={<Button size="sm" onClick={() => setCreateOpen(true)}>Add First Test Case</Button>}
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          {/* Case List */}
          <Card className="lg:col-span-4">
            <CardHeader>
              <CardTitle>Test Cases ({suite.test_cases.length})</CardTitle>
              <CardDescription>Select a test case to inspect or edit script</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2">
              {suite.test_cases.map((tc) => (
                <div
                  key={tc.id}
                  onClick={() => handleSelectCase(tc)}
                  className={`cursor-pointer rounded-md border p-3 transition-colors ${
                    selectedCase?.id === tc.id ? "border-primary bg-primary/10" : "hover:bg-accent/50"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="text-sm font-medium truncate">{tc.name}</div>
                    <Badge variant={statusVariant(tc.execution_status)}>{tc.execution_status}</Badge>
                  </div>
                  <div className="mt-1 flex items-center justify-between text-[11px] text-muted-foreground">
                    <span className="truncate font-mono">{tc.script_path}</span>
                    <span>{tc.is_enabled ? "Enabled" : "Disabled"}</span>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>

          {/* Python Script Editor & Case Actions */}
          <Card className="lg:col-span-8">
            {selectedCase && (
              <>
                <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <CardTitle>{selectedCase.name}</CardTitle>
                    <CardDescription className="mt-1">
                      {selectedCase.description || "Playwright test script"}
                      {selectedCase.expected_result && ` · Expected: ${selectedCase.expected_result}`}
                    </CardDescription>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handleToggleEnabled(selectedCase)}
                    >
                      {selectedCase.is_enabled ? "Disable" : "Enable"}
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={runningId !== null}
                      onClick={() => handleRunCase(selectedCase.id, "baseline")}
                    >
                      <Play className="h-3.5 w-3.5" /> Baseline
                    </Button>
                    <Button
                      size="sm"
                      disabled={runningId !== null}
                      onClick={() => handleRunCase(selectedCase.id, "healing")}
                    >
                      <Sparkles className="h-3.5 w-3.5" /> Heal &amp; Run
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="text-destructive"
                      onClick={() => handleDeleteCase(selectedCase.id)}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-medium text-muted-foreground">
                      Python Playwright Script (sandboxed AST-validated worker)
                    </span>
                    <Button size="sm" variant="secondary" onClick={handleSaveScript}>
                      <Save className="h-3.5 w-3.5" /> Save Script
                    </Button>
                  </div>
                  <PythonEditor value={editorScript} onChange={setEditorScript} heightClass="h-96" />
                </CardContent>
              </>
            )}
          </Card>
        </div>
      )}

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="New Playwright Test Case" className="max-w-2xl">
        <form onSubmit={handleCreateCase} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <label className="text-xs font-medium">Test Name</label>
              <Input value={newName} onChange={(e) => setNewName(e.target.value)} placeholder="Checkout Flow" required />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium">Expected Result</label>
              <Input value={newExpected} onChange={(e) => setNewExpected(e.target.value)} placeholder="Order confirmation banner visible" />
            </div>
          </div>
          <div className="space-y-1">
            <label className="text-xs font-medium">Description</label>
            <Textarea value={newDesc} onChange={(e) => setNewDesc(e.target.value)} className="min-h-[60px]" />
          </div>
          <div className="space-y-1">
            <label className="text-xs font-medium">Python Script (`def run_test(page, base_url):`)</label>
            <PythonEditor value={newScript} onChange={setNewScript} heightClass="h-64" />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button type="submit">Create Test Case</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
