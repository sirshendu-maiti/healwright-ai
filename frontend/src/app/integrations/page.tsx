"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Copy, GitBranch, Play, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";
import { formatDateTime } from "@/lib/utils";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Modal } from "@/components/ui/dialog";
import { Input, Select } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import type { IntegrationItem } from "@/types";

export default function IntegrationsPage() {
  const { projects, selectedProjectId } = useApp();
  const [items, setItems] = useState<IntegrationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [yamlPreview, setYamlPreview] = useState<{ workflow_path: string; yaml: string } | null>(null);
  const [createOpen, setCreateOpen] = useState(false);

  const [projectId, setProjectId] = useState<number>(selectedProjectId || projects[0]?.id || 1);
  const [owner, setOwner] = useState("");
  const [repo, setRepo] = useState("");
  const [branch, setBranch] = useState("main");
  const [secret, setSecret] = useState("");

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const q = selectedProjectId ? `?project_id=${selectedProjectId}` : "";
      const list = await apiRequest<IntegrationItem[]>(`/integrations${q}`);
      setItems(list);
      if (list.length > 0) {
        const y = await apiRequest<{ workflow_path: string; yaml: string }>(
          `/integrations/${list[0].id}/workflow-yaml`
        );
        setYamlPreview(y);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load integrations");
    } finally {
      setLoading(false);
    }
  }, [selectedProjectId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest("/integrations", {
        method: "POST",
        body: JSON.stringify({
          project_id: projectId,
          provider: "github_actions",
          repository_owner: owner,
          repository_name: repo,
          default_branch: branch,
          webhook_secret: secret || undefined,
          is_enabled: true,
        }),
      });
      toast.success("GitHub Actions integration saved");
      setCreateOpen(false);
      loadData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Save failed");
    }
  };

  const handleTriggerCI = async (id: number) => {
    try {
      const res = await apiRequest<{ run_code: string; status: string; exit_code: number }>(
        `/integrations/${id}/ci-trigger`,
        { method: "POST" }
      );
      toast.success(`CI Run ${res.run_code} completed (${res.status}, exit=${res.exit_code})`);
      loadData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "CI trigger failed");
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Remove this GitHub Actions integration?")) return;
    await apiRequest(`/integrations/${id}`, { method: "DELETE" });
    toast.success("Integration removed");
    loadData();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">CI/CD Integrations</h1>
          <p className="text-xs text-muted-foreground">
            Connect GitHub repositories, generate GitHub Actions workflow YAML, and distinguish healed runs from genuine failures.
          </p>
        </div>
        <Button size="sm" onClick={() => setCreateOpen(true)}>
          <Plus className="h-4 w-4" /> Connect Repository
        </Button>
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadData} />
      ) : items.length === 0 ? (
        <EmptyState
          icon={GitBranch}
          title="No CI integrations configured"
          description="Connect a GitHub repository to generate a workflow YAML and track automated CI runs."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="space-y-4">
            {items.map((item) => (
              <Card key={item.id}>
                <CardHeader className="flex flex-row items-start justify-between">
                  <div>
                    <CardTitle className="flex items-center gap-2">
                      <GitBranch className="h-4 w-4 text-primary" />
                      {item.repository_owner}/{item.repository_name}
                    </CardTitle>
                    <CardDescription className="mt-1">
                      Branch: <code>{item.default_branch}</code> · Workflow: <code>{item.workflow_path}</code>
                    </CardDescription>
                  </div>
                  {item.last_status && (
                    <Badge variant={statusVariant(item.last_status)}>{item.last_status}</Badge>
                  )}
                </CardHeader>
                <CardContent className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="text-muted-foreground">
                    Last CI run: {formatDateTime(item.last_triggered_at)}
                  </span>
                  <div className="flex items-center gap-2">
                    <Button size="sm" variant="outline" onClick={() => handleTriggerCI(item.id)}>
                      <Play className="h-3.5 w-3.5" /> Simulate CI Trigger
                    </Button>
                    <Button
                      size="icon"
                      variant="ghost"
                      className="text-destructive"
                      onClick={() => handleDelete(item.id)}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>

          {yamlPreview && (
            <Card>
              <CardHeader className="flex flex-row items-center justify-between">
                <div>
                  <CardTitle>GitHub Actions Workflow YAML</CardTitle>
                  <CardDescription>{yamlPreview.workflow_path}</CardDescription>
                </div>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    navigator.clipboard.writeText(yamlPreview.yaml);
                    toast.success("Workflow YAML copied");
                  }}
                >
                  <Copy className="h-3.5 w-3.5" /> Copy YAML
                </Button>
              </CardHeader>
              <CardContent>
                <pre className="max-h-96 overflow-auto rounded-md bg-slate-950 p-4 font-mono text-[11px] text-slate-100">
                  {yamlPreview.yaml}
                </pre>
              </CardContent>
            </Card>
          )}
        </div>
      )}

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Connect GitHub Repository">
        <form onSubmit={handleSave} className="space-y-3">
          <div className="space-y-1">
            <label className="text-xs font-medium">Project</label>
            <Select value={String(projectId)} onChange={(e) => setProjectId(Number(e.target.value))}>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </Select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1">
              <label className="text-xs font-medium">GitHub Owner / Org</label>
              <Input value={owner} onChange={(e) => setOwner(e.target.value)} required placeholder="acme-qa" />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium">Repository Name</label>
              <Input value={repo} onChange={(e) => setRepo(e.target.value)} required placeholder="web-app" />
            </div>
          </div>
          <div className="space-y-1">
            <label className="text-xs font-medium">Default Branch</label>
            <Input value={branch} onChange={(e) => setBranch(e.target.value)} required />
          </div>
          <div className="space-y-1">
            <label className="text-xs font-medium">CI Webhook Secret (optional, encrypted)</label>
            <Input type="password" value={secret} onChange={(e) => setSecret(e.target.value)} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button type="submit">Save Integration</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
