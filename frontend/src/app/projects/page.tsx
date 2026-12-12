"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ExternalLink, FolderKanban, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";
import { formatDateTime } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Modal } from "@/components/ui/dialog";
import { Input, Select, Textarea } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import type { Project } from "@/types";

const projectSchema = z.object({
  name: z.string().min(2, "Project name is required"),
  description: z.string().optional(),
  target_url: z.string().url("Enter a valid http(s) URL"),
  environment: z.enum(["development", "staging", "production"]),
  repository_url: z.string().optional(),
  browser_config: z.enum(["chromium", "firefox", "webkit"]),
});

type ProjectForm = z.infer<typeof projectSchema>;

export default function ProjectsPage() {
  const { refreshProjects } = useApp();
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [envFilter, setEnvFilter] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Project | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<ProjectForm>({
    resolver: zodResolver(projectSchema),
    defaultValues: {
      environment: "development",
      browser_config: "chromium",
    },
  });

  const loadProjects = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (search) params.set("search", search);
      if (envFilter) params.set("environment", envFilter);
      const q = params.toString() ? `?${params.toString()}` : "";
      const list = await apiRequest<Project[]>(`/projects${q}`);
      setProjects(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load projects");
    } finally {
      setLoading(false);
    }
  }, [search, envFilter]);

  useEffect(() => {
    loadProjects();
  }, [loadProjects]);

  const openCreate = () => {
    setEditing(null);
    reset({
      name: "",
      description: "",
      target_url: "http://127.0.0.1:3001",
      environment: "development",
      repository_url: "",
      browser_config: "chromium",
    });
    setModalOpen(true);
  };

  const openEdit = (p: Project) => {
    setEditing(p);
    reset({
      name: p.name,
      description: p.description || "",
      target_url: p.target_url,
      environment: p.environment,
      repository_url: p.repository_url || "",
      browser_config: p.browser_config,
    });
    setModalOpen(true);
  };

  const onSubmit = async (values: ProjectForm) => {
    try {
      if (editing) {
        await apiRequest(`/projects/${editing.id}`, {
          method: "PUT",
          body: JSON.stringify(values),
        });
        toast.success("Project updated");
      } else {
        await apiRequest("/projects", {
          method: "POST",
          body: JSON.stringify(values),
        });
        toast.success("Project created");
      }
      setModalOpen(false);
      await loadProjects();
      await refreshProjects();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to save project");
    }
  };

  const handleDelete = async (p: Project) => {
    if (!confirm(`Delete project '${p.name}' and all its suites, runs, and fingerprints?`)) return;
    try {
      await apiRequest(`/projects/${p.id}`, { method: "DELETE" });
      toast.success("Project deleted");
      await loadProjects();
      await refreshProjects();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Delete failed");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Projects</h1>
          <p className="text-xs text-muted-foreground">
            Manage isolated UI automation workspaces, target environments, and browser profiles.
          </p>
        </div>
        <Button size="sm" onClick={openCreate}>
          <Plus className="h-4 w-4" /> New Project
        </Button>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search projects by name, description, or URL..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>
        <Select
          value={envFilter}
          onChange={(e) => setEnvFilter(e.target.value)}
          className="sm:w-44"
        >
          <option value="">All Environments</option>
          <option value="development">Development</option>
          <option value="staging">Staging</option>
          <option value="production">Production</option>
        </Select>
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadProjects} />
      ) : projects.length === 0 ? (
        <EmptyState
          icon={FolderKanban}
          title="No projects found"
          description="Create your first automation project to connect a web application and run Playwright suites."
          action={<Button size="sm" onClick={openCreate}>Create Project</Button>}
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {projects.map((p) => (
            <Card key={p.id} className="flex flex-col justify-between">
              <CardHeader>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <Link href={`/projects/${p.id}`} className="hover:underline">
                      <CardTitle className="text-base">{p.name}</CardTitle>
                    </Link>
                    <CardDescription className="mt-1 line-clamp-2">
                      {p.description || "No description provided."}
                    </CardDescription>
                  </div>
                  <Badge variant="outline">{p.environment}</Badge>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-1.5 text-xs">
                  <div className="flex items-center justify-between text-muted-foreground">
                    <span>Target URL</span>
                    <a
                      href={p.target_url}
                      target="_blank"
                      rel="noreferrer"
                      className="flex items-center gap-1 text-primary hover:underline truncate max-w-[200px]"
                    >
                      {p.target_url} <ExternalLink className="h-3 w-3 shrink-0" />
                    </a>
                  </div>
                  <div className="flex items-center justify-between text-muted-foreground">
                    <span>Browser</span>
                    <span className="font-medium text-foreground capitalize">{p.browser_config}</span>
                  </div>
                  <div className="flex items-center justify-between text-muted-foreground">
                    <span>Updated</span>
                    <span>{formatDateTime(p.updated_at)}</span>
                  </div>
                </div>

                <div className="grid grid-cols-4 gap-2 rounded-md border bg-muted/30 p-2 text-center text-xs">
                  <div>
                    <div className="font-bold">{p.suite_count}</div>
                    <div className="text-[10px] text-muted-foreground">Suites</div>
                  </div>
                  <div>
                    <div className="font-bold">{p.test_case_count}</div>
                    <div className="text-[10px] text-muted-foreground">Cases</div>
                  </div>
                  <div>
                    <div className="font-bold">{p.run_count}</div>
                    <div className="text-[10px] text-muted-foreground">Runs</div>
                  </div>
                  <div>
                    <div className="font-bold text-blue-400">{p.healing_count}</div>
                    <div className="text-[10px] text-muted-foreground">Healed</div>
                  </div>
                </div>

                <div className="flex items-center justify-between pt-1">
                  <Link href={`/projects/${p.id}`}>
                    <Button variant="outline" size="sm">Open Details</Button>
                  </Link>
                  <div className="flex items-center gap-1">
                    <Button variant="ghost" size="icon" onClick={() => openEdit(p)} title="Edit">
                      <Pencil className="h-3.5 w-3.5" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() => handleDelete(p)}
                      title="Delete"
                      className="text-destructive hover:text-destructive"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? "Edit Project" : "Create Automation Project"}
        description="Configure target application endpoint and Playwright runtime defaults."
      >
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div className="space-y-1">
            <label className="text-xs font-medium">Project Name</label>
            <Input placeholder="e.g. ShopPulse Web E2E" {...register("name")} />
            {errors.name && <p className="text-xs text-destructive">{errors.name.message}</p>}
          </div>

          <div className="space-y-1">
            <label className="text-xs font-medium">Description</label>
            <Textarea placeholder="Scope and ownership details..." {...register("description")} />
          </div>

          <div className="space-y-1">
            <label className="text-xs font-medium">Target Application URL</label>
            <Input placeholder="http://127.0.0.1:3001" {...register("target_url")} />
            {errors.target_url && <p className="text-xs text-destructive">{errors.target_url.message}</p>}
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1">
              <label className="text-xs font-medium">Environment</label>
              <Select {...register("environment")}>
                <option value="development">Development</option>
                <option value="staging">Staging</option>
                <option value="production">Production</option>
              </Select>
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium">Browser Engine</label>
              <Select {...register("browser_config")}>
                <option value="chromium">Chromium</option>
                <option value="firefox">Firefox</option>
                <option value="webkit">WebKit</option>
              </Select>
            </div>
          </div>

          <div className="space-y-1">
            <label className="text-xs font-medium">Repository URL (optional)</label>
            <Input placeholder="https://github.com/org/repo" {...register("repository_url")} />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? "Saving..." : editing ? "Update Project" : "Create Project"}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
