"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Database, GitCompare, Plus, Search, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { apiRequest, artifactUrl } from "@/lib/api";
import { useApp } from "@/lib/auth-context";
import { formatDateTime } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Modal } from "@/components/ui/dialog";
import { Input, Select } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import type { ElementFingerprint } from "@/types";

export default function BaselinesPage() {
  const { projects, selectedProjectId } = useApp();
  const [baselines, setBaselines] = useState<ElementFingerprint[]>([]);
  const [selected, setSelected] = useState<ElementFingerprint | null>(null);
  const [versions, setVersions] = useState<ElementFingerprint[]>([]);
  const [compareDiff, setCompareDiff] = useState<Array<{ field: string; version_a: unknown; version_b: unknown }> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [activeOnly, setActiveOnly] = useState(true);

  const [createOpen, setCreateOpen] = useState(false);
  const [newElemName, setNewElemName] = useState("");
  const [newTag, setNewTag] = useState("button");
  const [newId, setNewId] = useState("");
  const [newText, setNewText] = useState("");
  const [newCss, setNewCss] = useState("");
  const [newUrl, setNewUrl] = useState("http://127.0.0.1:3001");

  const loadBaselines = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (selectedProjectId) params.set("project_id", String(selectedProjectId));
      params.set("active_only", String(activeOnly));
      if (search) params.set("search", search);
      const list = await apiRequest<ElementFingerprint[]>(`/baselines?${params.toString()}`);
      setBaselines(list);
      if (list.length > 0 && !selected) {
        setSelected(list[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load baselines");
    } finally {
      setLoading(false);
    }
  }, [selectedProjectId, activeOnly, search]);

  useEffect(() => {
    loadBaselines();
  }, [loadBaselines]);

  useEffect(() => {
    if (!selected) {
      setVersions([]);
      setCompareDiff(null);
      return;
    }
    apiRequest<ElementFingerprint[]>(`/baselines/${selected.id}/versions`)
      .then((vers) => {
        setVersions(vers);
        if (vers.length >= 2) {
          apiRequest<{ differences: Array<{ field: string; version_a: unknown; version_b: unknown }> }>(
            `/baselines/compare?baseline_a=${vers[1].id}&baseline_b=${vers[0].id}`
          )
            .then((res) => setCompareDiff(res.differences))
            .catch(() => setCompareDiff(null));
        } else {
          setCompareDiff(null);
        }
      })
      .catch(() => {});
  }, [selected]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    const projectId = selectedProjectId || projects[0]?.id;
    if (!projectId) {
      toast.error("Select or create a project first");
      return;
    }
    try {
      await apiRequest("/baselines", {
        method: "POST",
        body: JSON.stringify({
          project_id: projectId,
          element_name: newElemName,
          tag_name: newTag,
          element_id: newId || null,
          inner_text: newText || null,
          css_selector: newCss || (newId ? `#${newId}` : newTag),
          page_url: newUrl,
        }),
      });
      toast.success("Baseline fingerprint created");
      setCreateOpen(false);
      setNewElemName("");
      loadBaselines();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to create baseline");
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Delete this baseline fingerprint?")) return;
    try {
      await apiRequest(`/baselines/${id}`, { method: "DELETE" });
      toast.success("Baseline deleted");
      setSelected(null);
      loadBaselines();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Delete failed");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Baseline Repository</h1>
          <p className="text-xs text-muted-foreground">
            Inspect DOM element fingerprints, bounding boxes, parent/children signatures, and version comparisons.
          </p>
        </div>
        <Button size="sm" onClick={() => setCreateOpen(true)}>
          <Plus className="h-4 w-4" /> Add Fingerprint
        </Button>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[240px] max-w-md">
          <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search by element name, ID, text, selector..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>
        <Select
          value={activeOnly ? "active" : "all"}
          onChange={(e) => setActiveOnly(e.target.value === "active")}
          className="w-44"
        >
          <option value="active">Active Versions Only</option>
          <option value="all">All Versions</option>
        </Select>
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadBaselines} />
      ) : baselines.length === 0 ? (
        <EmptyState
          icon={Database}
          title="No baseline fingerprints stored"
          description="Execute a test suite in Baseline mode to capture DOM fingerprints automatically."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          {/* Table */}
          <Card className="lg:col-span-7 overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b bg-muted/40 text-left text-muted-foreground">
                  <th className="p-3 font-medium">Element Name</th>
                  <th className="p-3 font-medium">Tag</th>
                  <th className="p-3 font-medium">CSS Selector</th>
                  <th className="p-3 font-medium">Version</th>
                  <th className="p-3 font-medium">Updated</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {baselines.map((fp) => (
                  <tr
                    key={fp.id}
                    onClick={() => setSelected(fp)}
                    className={`cursor-pointer hover:bg-accent/50 ${
                      selected?.id === fp.id ? "bg-primary/10" : ""
                    }`}
                  >
                    <td className="p-3 font-medium">{fp.element_name}</td>
                    <td className="p-3 font-mono">&lt;{fp.tag_name}&gt;</td>
                    <td className="p-3 font-mono text-[11px] max-w-[180px] truncate">{fp.css_selector || "—"}</td>
                    <td className="p-3">
                      <Badge variant={fp.is_active ? "success" : "outline"}>v{fp.version}</Badge>
                    </td>
                    <td className="p-3 text-muted-foreground">{formatDateTime(fp.updated_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>

          {/* Inspector */}
          <Card className="lg:col-span-5">
            {selected ? (
              <>
                <CardHeader className="flex flex-row items-start justify-between">
                  <div>
                    <CardTitle>{selected.element_name}</CardTitle>
                    <CardDescription className="font-mono text-[11px] mt-1">
                      v{selected.version} · {selected.page_url}
                    </CardDescription>
                  </div>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="text-destructive"
                    onClick={() => handleDelete(selected.id)}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </CardHeader>
                <CardContent className="space-y-4 text-xs">
                  <div className="grid grid-cols-2 gap-2">
                    <div className="rounded border p-2"><span className="text-muted-foreground">Tag:</span> <code>{selected.tag_name}</code></div>
                    <div className="rounded border p-2"><span className="text-muted-foreground">ID:</span> <code>{selected.element_id || "—"}</code></div>
                    <div className="rounded border p-2"><span className="text-muted-foreground">ARIA Role:</span> <code>{selected.aria_role || "—"}</code></div>
                    <div className="rounded border p-2"><span className="text-muted-foreground">Parent:</span> <code>{selected.parent_tag || "—"}#{selected.parent_id || ""}</code></div>
                    <div className="rounded border p-2 col-span-2"><span className="text-muted-foreground">Inner Text:</span> {selected.inner_text || "—"}</div>
                    <div className="rounded border p-2 col-span-2 break-all"><span className="text-muted-foreground">CSS Selector:</span> <code>{selected.css_selector || "—"}</code></div>
                    <div className="rounded border p-2 col-span-2 break-all"><span className="text-muted-foreground">XPath:</span> <code>{selected.xpath || "—"}</code></div>
                    <div className="rounded border p-2 col-span-2">
                      <span className="text-muted-foreground">Classes:</span>{" "}
                      {selected.css_classes.length ? selected.css_classes.join(", ") : "none"}
                    </div>
                    <div className="rounded border p-2 col-span-2">
                      <span className="text-muted-foreground">Bounding Box:</span>{" "}
                      x={selected.bbox_x}, y={selected.bbox_y}, w={selected.bbox_width}, h={selected.bbox_height}
                    </div>
                  </div>

                  {selected.screenshot_path && (
                    <div>
                      <div className="font-medium text-muted-foreground mb-1">Element Snapshot</div>
                      <img
                        src={artifactUrl(selected.screenshot_path) || ""}
                        alt={selected.element_name}
                        className="max-h-36 rounded border object-contain bg-slate-950 p-1"
                      />
                    </div>
                  )}

                  {versions.length > 1 && compareDiff && (
                    <div className="rounded-md border bg-muted/30 p-3 space-y-2">
                      <div className="flex items-center gap-1.5 font-semibold">
                        <GitCompare className="h-3.5 w-3.5 text-primary" /> Version Comparison (v{versions[1].version} → v{versions[0].version})
                      </div>
                      {compareDiff.length === 0 ? (
                        <div className="text-muted-foreground">No structural differences.</div>
                      ) : (
                        <div className="space-y-1">
                          {compareDiff.map((d) => (
                            <div key={d.field} className="font-mono text-[11px]">
                              <span className="text-muted-foreground">{d.field}:</span>{" "}
                              <span className="text-red-400 line-through">{JSON.stringify(d.version_a)}</span>{" "}
                              → <span className="text-emerald-400">{JSON.stringify(d.version_b)}</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </CardContent>
              </>
            ) : (
              <CardContent className="py-12 text-center text-xs text-muted-foreground">
                Select a fingerprint to inspect attributes.
              </CardContent>
            )}
          </Card>
        </div>
      )}

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create Manual Baseline Fingerprint">
        <form onSubmit={handleCreate} className="space-y-3">
          <div className="space-y-1">
            <label className="text-xs font-medium">Element Name</label>
            <Input value={newElemName} onChange={(e) => setNewElemName(e.target.value)} required placeholder="Sign In Button" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1">
              <label className="text-xs font-medium">HTML Tag</label>
              <Input value={newTag} onChange={(e) => setNewTag(e.target.value)} required />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium">Element ID</label>
              <Input value={newId} onChange={(e) => setNewId(e.target.value)} placeholder="login-btn" />
            </div>
          </div>
          <div className="space-y-1">
            <label className="text-xs font-medium">Inner Text</label>
            <Input value={newText} onChange={(e) => setNewText(e.target.value)} placeholder="Sign In" />
          </div>
          <div className="space-y-1">
            <label className="text-xs font-medium">CSS Selector</label>
            <Input value={newCss} onChange={(e) => setNewCss(e.target.value)} placeholder="#login-btn" />
          </div>
          <div className="space-y-1">
            <label className="text-xs font-medium">Page URL</label>
            <Input value={newUrl} onChange={(e) => setNewUrl(e.target.value)} required />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button type="submit">Save Baseline</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
