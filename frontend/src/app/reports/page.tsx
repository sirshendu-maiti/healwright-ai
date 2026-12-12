"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Download, Eye, FileText, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { apiRequest, getStoredToken, reportDownloadUrl } from "@/lib/api";
import { useApp } from "@/lib/auth-context";
import { formatDateTime } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Modal } from "@/components/ui/dialog";
import { Select } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import type { ReportItem, TestRun } from "@/types";

export default function ReportsPage() {
  const { selectedProjectId } = useApp();
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [runs, setRuns] = useState<TestRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedRunId, setSelectedRunId] = useState<string>("");
  const [format, setFormat] = useState<"html" | "json" | "pdf">("html");
  const [generating, setGenerating] = useState(false);

  const [previewOpen, setPreviewOpen] = useState(false);
  const [previewData, setPreviewData] = useState<{ format: string; content?: string; summary?: Record<string, unknown> } | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const q = selectedProjectId ? `?project_id=${selectedProjectId}` : "";
      const [repList, runList] = await Promise.all([
        apiRequest<ReportItem[]>(`/reports${q}`),
        apiRequest<TestRun[]>(`/executions${q}`),
      ]);
      setReports(repList);
      setRuns(runList);
      if (runList.length > 0 && !selectedRunId) {
        setSelectedRunId(String(runList[0].id));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load reports");
    } finally {
      setLoading(false);
    }
  }, [selectedProjectId, selectedRunId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedRunId) {
      toast.error("Select an execution run first");
      return;
    }
    setGenerating(true);
    try {
      await apiRequest<ReportItem>("/reports/generate", {
        method: "POST",
        body: JSON.stringify({ run_id: Number(selectedRunId), format }),
      });
      toast.success(`${format.toUpperCase()} report generated`);
      loadData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Generation failed");
    } finally {
      setGenerating(false);
    }
  };

  const handlePreview = async (rep: ReportItem) => {
    try {
      const res = await apiRequest<{ format: string; content?: string; summary?: Record<string, unknown> }>(
        `/reports/${rep.id}/preview`
      );
      setPreviewData(res);
      setPreviewOpen(true);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Preview failed");
    }
  };

  const handleDownload = async (rep: ReportItem) => {
    const token = getStoredToken();
    const res = await fetch(reportDownloadUrl(rep.id), {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = rep.file_path.split("/").pop() || `report.${rep.format}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Delete this generated report?")) return;
    try {
      await apiRequest(`/reports/${id}`, { method: "DELETE" });
      toast.success("Report deleted");
      loadData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Delete failed");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Reports</h1>
        <p className="text-xs text-muted-foreground">
          Generate, preview, and download execution &amp; healing reports in HTML, JSON, and PDF formats.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Generate New Report</CardTitle>
          <CardDescription>Select a completed test run and export format</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleGenerate} className="flex flex-wrap items-end gap-3">
            <div className="space-y-1 flex-1 min-w-[220px]">
              <label className="text-xs font-medium">Test Execution Run</label>
              <Select value={selectedRunId} onChange={(e) => setSelectedRunId(e.target.value)}>
                {runs.length === 0 && <option value="">No executions available</option>}
                {runs.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.run_code} ({r.mode} · {r.status})
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1 w-40">
              <label className="text-xs font-medium">Format</label>
              <Select value={format} onChange={(e) => setFormat(e.target.value as "html" | "json" | "pdf")}>
                <option value="html">HTML Report</option>
                <option value="json">JSON Report</option>
                <option value="pdf">PDF Report</option>
              </Select>
            </div>
            <Button type="submit" disabled={generating || !selectedRunId}>
              <Plus className="h-4 w-4" /> {generating ? "Generating..." : "Generate Report"}
            </Button>
          </form>
        </CardContent>
      </Card>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadData} />
      ) : reports.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No reports generated yet"
          description="Select a test run above to generate an HTML, JSON, or PDF report."
        />
      ) : (
        <Card>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b bg-muted/40 text-left text-muted-foreground">
                  <th className="p-3 font-medium">Title</th>
                  <th className="p-3 font-medium">Format</th>
                  <th className="p-3 font-medium">Summary</th>
                  <th className="p-3 font-medium">Generated</th>
                  <th className="p-3 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {reports.map((rep) => {
                  const s = rep.summary_json as Record<string, number | string>;
                  return (
                    <tr key={rep.id} className="hover:bg-accent/50">
                      <td className="p-3 font-medium">{rep.title}</td>
                      <td className="p-3"><Badge variant="outline" className="uppercase">{rep.format}</Badge></td>
                      <td className="p-3 text-muted-foreground">
                        Total: {s.total_tests ?? 0} · Passed: {s.passed_tests ?? 0} · Healed: {s.healed_tests ?? 0} · Failed: {s.failed_tests ?? 0}
                      </td>
                      <td className="p-3 text-muted-foreground">{formatDateTime(rep.created_at)}</td>
                      <td className="p-3 text-right">
                        <div className="inline-flex items-center gap-1">
                          <Button variant="ghost" size="sm" onClick={() => handlePreview(rep)}>
                            <Eye className="h-3.5 w-3.5" /> Preview
                          </Button>
                          <Button variant="outline" size="sm" onClick={() => handleDownload(rep)}>
                            <Download className="h-3.5 w-3.5" /> Download
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            className="text-destructive"
                            onClick={() => handleDelete(rep.id)}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      <Modal open={previewOpen} onClose={() => setPreviewOpen(false)} title="Report Preview" className="max-w-4xl">
        {previewData?.format === "html" && previewData.content ? (
          <iframe
            srcDoc={previewData.content}
            className="h-[70vh] w-full rounded-md border bg-white"
            title="HTML Report Preview"
          />
        ) : (
          <pre className="max-h-[70vh] overflow-auto rounded-md bg-slate-950 p-4 font-mono text-xs text-slate-100">
            {previewData?.content || JSON.stringify(previewData?.summary, null, 2)}
          </pre>
        )}
      </Modal>
    </div>
  );
}
