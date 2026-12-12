"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Activity, CheckCircle2, Globe, Lock, Plus, Trash2, Wifi } from "lucide-react";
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
import type { Application } from "@/types";

const appSchema = z.object({
  project_id: z.coerce.number().min(1, "Select a project"),
  name: z.string().min(2, "Application name is required"),
  base_url: z.string().url("Enter a valid http(s) URL"),
  environment: z.enum(["development", "staging", "production"]),
  browser: z.enum(["chromium", "firefox", "webkit"]),
  auth_type: z.enum(["none", "basic", "bearer", "form", "headers"]),
  auth_token: z.string().optional(),
  auth_username: z.string().optional(),
  auth_password: z.string().optional(),
  timeout_ms: z.coerce.number().min(1000).max(120000),
});

type AppForm = z.infer<typeof appSchema>;

export default function ApplicationsPage() {
  const { projects, selectedProjectId } = useApp();
  const [apps, setApps] = useState<Application[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [busyId, setBusyId] = useState<number | null>(null);

  const {
    register,
    handleSubmit,
    watch,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<AppForm>({
    resolver: zodResolver(appSchema),
    defaultValues: {
      project_id: selectedProjectId || projects[0]?.id || 1,
      environment: "development",
      browser: "chromium",
      auth_type: "none",
      timeout_ms: 15000,
    },
  });

  const authType = watch("auth_type");

  const loadApps = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const q = selectedProjectId ? `?project_id=${selectedProjectId}` : "";
      const list = await apiRequest<Application[]>(`/applications${q}`);
      setApps(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load applications");
    } finally {
      setLoading(false);
    }
  }, [selectedProjectId]);

  useEffect(() => {
    loadApps();
  }, [loadApps]);

  const onSubmit = async (values: AppForm) => {
    let auth_config: Record<string, unknown> | undefined = undefined;
    if (values.auth_type === "bearer" && values.auth_token) {
      auth_config = { token: values.auth_token };
    } else if (values.auth_type === "basic" && values.auth_username) {
      auth_config = { username: values.auth_username, password: values.auth_password || "" };
    }

    try {
      await apiRequest("/applications", {
        method: "POST",
        body: JSON.stringify({
          project_id: values.project_id,
          name: values.name,
          base_url: values.base_url,
          environment: values.environment,
          browser: values.browser,
          auth_type: values.auth_type,
          auth_config,
          timeout_ms: values.timeout_ms,
        }),
      });
      toast.success("Application registered");
      setModalOpen(false);
      loadApps();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to register application");
    }
  };

  const handleValidate = async (id: number) => {
    setBusyId(id);
    try {
      const updated = await apiRequest<Application>(`/applications/${id}/validate`, { method: "POST" });
      toast[updated.connection_status === "connected" ? "success" : "error"](
        updated.last_status_message || updated.connection_status
      );
      loadApps();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Connectivity check failed");
    } finally {
      setBusyId(null);
    }
  };

  const handleSession = async (id: number) => {
    setBusyId(id);
    try {
      const res = await apiRequest<{ title: string; interactive_elements: number; browser: string }>(
        `/applications/${id}/session`,
        { method: "POST" }
      );
      toast.success(`Playwright (${res.browser}) loaded '${res.title}' (${res.interactive_elements} interactive elements)`);
      loadApps();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Session launch failed");
    } finally {
      setBusyId(null);
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Remove this registered application?")) return;
    try {
      await apiRequest(`/applications/${id}`, { method: "DELETE" });
      toast.success("Application removed");
      loadApps();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Delete failed");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Target Applications</h1>
          <p className="text-xs text-muted-foreground">
            Register web applications, encrypted credentials, browser engines, and validate live Playwright connectivity.
          </p>
        </div>
        <Button
          size="sm"
          onClick={() => {
            reset({
              project_id: selectedProjectId || projects[0]?.id || 1,
              name: "",
              base_url: "http://127.0.0.1:3001",
              environment: "development",
              browser: "chromium",
              auth_type: "none",
              timeout_ms: 15000,
            });
            setModalOpen(true);
          }}
        >
          <Plus className="h-4 w-4" /> Register Application
        </Button>
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadApps} />
      ) : apps.length === 0 ? (
        <EmptyState
          icon={Globe}
          title="No target applications registered"
          description="Connect a web application URL to verify Playwright reachability and run automated suites."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {apps.map((app) => (
            <Card key={app.id}>
              <CardHeader>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <CardTitle>{app.name}</CardTitle>
                    <CardDescription className="mt-1 font-mono text-[11px]">{app.base_url}</CardDescription>
                  </div>
                  <Badge variant={statusVariant(app.connection_status)}>{app.connection_status}</Badge>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <div className="rounded-md border p-2">
                    <span className="text-muted-foreground">Browser:</span>{" "}
                    <span className="font-medium capitalize">{app.browser}</span>
                  </div>
                  <div className="rounded-md border p-2">
                    <span className="text-muted-foreground">Timeout:</span>{" "}
                    <span className="font-medium">{app.timeout_ms} ms</span>
                  </div>
                  <div className="rounded-md border p-2">
                    <span className="text-muted-foreground">Environment:</span>{" "}
                    <span className="font-medium capitalize">{app.environment}</span>
                  </div>
                  <div className="rounded-md border p-2 flex items-center gap-1">
                    <Lock className="h-3 w-3 text-muted-foreground" />
                    <span className="text-muted-foreground">Auth:</span>{" "}
                    <span className="font-medium uppercase">{app.auth_type}</span>
                  </div>
                </div>

                {app.last_status_message && (
                  <div className="rounded-md bg-muted/40 px-3 py-2 text-xs text-muted-foreground">
                    <div>{app.last_status_message}</div>
                    <div className="text-[10px] mt-0.5">Checked: {formatDateTime(app.last_checked_at)}</div>
                  </div>
                )}

                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={busyId === app.id}
                      onClick={() => handleValidate(app.id)}
                    >
                      <Wifi className="h-3.5 w-3.5" /> Validate URL
                    </Button>
                    <Button
                      size="sm"
                      disabled={busyId === app.id}
                      onClick={() => handleSession(app.id)}
                    >
                      <Activity className="h-3.5 w-3.5" /> Launch Test Session
                    </Button>
                  </div>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="text-destructive"
                    onClick={() => handleDelete(app.id)}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title="Register Web Application"
        description="Credentials are encrypted with Fernet at rest and never exposed in client responses."
      >
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div className="space-y-1">
            <label className="text-xs font-medium">Project</label>
            <Select {...register("project_id")}>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </Select>
          </div>
          <div className="space-y-1">
            <label className="text-xs font-medium">Application Name</label>
            <Input placeholder="Customer Portal Staging" {...register("name")} />
            {errors.name && <p className="text-xs text-destructive">{errors.name.message}</p>}
          </div>
          <div className="space-y-1">
            <label className="text-xs font-medium">Base URL</label>
            <Input placeholder="http://127.0.0.1:3001" {...register("base_url")} />
            {errors.base_url && <p className="text-xs text-destructive">{errors.base_url.message}</p>}
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div className="space-y-1">
              <label className="text-xs font-medium">Environment</label>
              <Select {...register("environment")}>
                <option value="development">Development</option>
                <option value="staging">Staging</option>
                <option value="production">Production</option>
              </Select>
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium">Browser</label>
              <Select {...register("browser")}>
                <option value="chromium">Chromium</option>
                <option value="firefox">Firefox</option>
                <option value="webkit">WebKit</option>
              </Select>
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium">Timeout (ms)</label>
              <Input type="number" {...register("timeout_ms")} />
            </div>
          </div>
          <div className="space-y-1">
            <label className="text-xs font-medium">Authentication</label>
            <Select {...register("auth_type")}>
              <option value="none">None</option>
              <option value="bearer">Bearer Token</option>
              <option value="basic">HTTP Basic Auth</option>
              <option value="headers">Custom Headers</option>
            </Select>
          </div>

          {authType === "bearer" && (
            <div className="space-y-1">
              <label className="text-xs font-medium">Bearer Token (encrypted at rest)</label>
              <Input type="password" placeholder="Secret token" {...register("auth_token")} />
            </div>
          )}

          {authType === "basic" && (
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <label className="text-xs font-medium">Username</label>
                <Input {...register("auth_username")} />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium">Password</label>
                <Input type="password" {...register("auth_password")} />
              </div>
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button type="submit" disabled={isSubmitting}>
              <CheckCircle2 className="h-4 w-4" /> Register Application
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
