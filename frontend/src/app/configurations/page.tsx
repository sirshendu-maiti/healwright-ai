"use client";

import React, { useCallback, useEffect, useState } from "react";
import { RotateCcw, Save } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { ErrorState, LoadingState } from "@/components/ui/states";
import type { Configuration } from "@/types";

export default function ConfigurationsPage() {
  const { selectedProjectId } = useApp();
  const [cfg, setCfg] = useState<Configuration | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const loadConfig = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const q = selectedProjectId ? `?project_id=${selectedProjectId}` : "";
      const data = await apiRequest<Configuration>(`/configurations${q}`);
      setCfg(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load configuration");
    } finally {
      setLoading(false);
    }
  }, [selectedProjectId]);

  useEffect(() => {
    loadConfig();
  }, [loadConfig]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!cfg) return;
    setSaving(true);
    try {
      const updated = await apiRequest<Configuration>("/configurations", {
        method: "PUT",
        body: JSON.stringify({
          project_id: selectedProjectId || null,
          browser: cfg.browser,
          headless: cfg.headless,
          execution_timeout_ms: Number(cfg.execution_timeout_ms),
          retry_attempts: Number(cfg.retry_attempts),
          retry_delay_ms: Number(cfg.retry_delay_ms),
          capture_screenshots: cfg.capture_screenshots,
          baseline_update_policy: cfg.baseline_update_policy,
          enable_semantic_similarity: cfg.enable_semantic_similarity,
          logging_level: cfg.logging_level,
          threshold: {
            confidence_threshold: Number(cfg.threshold.confidence_threshold),
            ambiguity_margin: Number(cfg.threshold.ambiguity_margin),
            weight_text: Number(cfg.threshold.weight_text),
            weight_class: Number(cfg.threshold.weight_class),
            weight_attribute: Number(cfg.threshold.weight_attribute),
            weight_position: Number(cfg.threshold.weight_position),
            weight_parent: Number(cfg.threshold.weight_parent),
            weight_role: Number(cfg.threshold.weight_role),
            weight_semantic: Number(cfg.threshold.weight_semantic),
          },
        }),
      });
      setCfg(updated);
      toast.success("Configuration saved to database");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Save failed");
    } finally {
      setSaving(false);
    }
  };

  const handleRestore = async () => {
    try {
      const q = selectedProjectId ? `?project_id=${selectedProjectId}` : "";
      const restored = await apiRequest<Configuration>(`/configurations/restore-defaults${q}`, {
        method: "POST",
      });
      setCfg(restored);
      toast.success("Restored default weights & thresholds");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Restore failed");
    }
  };

  if (loading) return <LoadingState />;
  if (error) return <ErrorState message={error} onRetry={loadConfig} />;
  if (!cfg) return null;

  const weightSum =
    Number(cfg.threshold.weight_text) +
    Number(cfg.threshold.weight_class) +
    Number(cfg.threshold.weight_attribute) +
    Number(cfg.threshold.weight_position) +
    Number(cfg.threshold.weight_parent) +
    Number(cfg.threshold.weight_role) +
    (cfg.enable_semantic_similarity ? Number(cfg.threshold.weight_semantic) : 0);

  return (
    <form onSubmit={handleSave} className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Engine Configurations</h1>
          <p className="text-xs text-muted-foreground">
            Scope: {selectedProjectId ? `Project #${selectedProjectId}` : "Global Platform Defaults"} · Loaded directly by the Playwright Execution Manager.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button type="button" variant="outline" size="sm" onClick={handleRestore}>
            <RotateCcw className="h-3.5 w-3.5" /> Restore Defaults
          </Button>
          <Button type="submit" size="sm" disabled={saving}>
            <Save className="h-3.5 w-3.5" /> {saving ? "Saving..." : "Save Configuration"}
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Playwright Runtime &amp; Retry Policy</CardTitle>
            <CardDescription>Browser selection, timeouts, and baseline persistence</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1">
                <label className="font-medium">Default Browser</label>
                <Select
                  value={cfg.browser}
                  onChange={(e) => setCfg({ ...cfg, browser: e.target.value as Configuration["browser"] })}
                >
                  <option value="chromium">Chromium</option>
                  <option value="firefox">Firefox</option>
                  <option value="webkit">WebKit</option>
                </Select>
              </div>
              <div className="space-y-1">
                <label className="font-medium">Logging Level</label>
                <Select
                  value={cfg.logging_level}
                  onChange={(e) =>
                    setCfg({ ...cfg, logging_level: e.target.value as Configuration["logging_level"] })
                  }
                >
                  <option value="DEBUG">DEBUG</option>
                  <option value="INFO">INFO</option>
                  <option value="WARNING">WARNING</option>
                  <option value="ERROR">ERROR</option>
                </Select>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div className="space-y-1">
                <label className="font-medium">Timeout (ms)</label>
                <Input
                  type="number"
                  min={1000}
                  max={120000}
                  value={cfg.execution_timeout_ms}
                  onChange={(e) => setCfg({ ...cfg, execution_timeout_ms: Number(e.target.value) })}
                />
              </div>
              <div className="space-y-1">
                <label className="font-medium">Retry Attempts</label>
                <Input
                  type="number"
                  min={0}
                  max={5}
                  value={cfg.retry_attempts}
                  onChange={(e) => setCfg({ ...cfg, retry_attempts: Number(e.target.value) })}
                />
              </div>
              <div className="space-y-1">
                <label className="font-medium">Retry Delay (ms)</label>
                <Input
                  type="number"
                  min={0}
                  max={10000}
                  value={cfg.retry_delay_ms}
                  onChange={(e) => setCfg({ ...cfg, retry_delay_ms: Number(e.target.value) })}
                />
              </div>
            </div>

            <div className="space-y-1">
              <label className="font-medium">Baseline Update Policy</label>
              <Select
                value={cfg.baseline_update_policy}
                onChange={(e) =>
                  setCfg({
                    ...cfg,
                    baseline_update_policy: e.target.value as Configuration["baseline_update_policy"],
                  })
                }
              >
                <option value="auto_on_heal">Auto-update baseline on verified heal</option>
                <option value="manual_approval">Require manual approval</option>
                <option value="never">Never overwrite baseline</option>
              </Select>
            </div>

            <div className="space-y-2 pt-2">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={cfg.headless}
                  onChange={(e) => setCfg({ ...cfg, headless: e.target.checked })}
                />
                <span>Run browsers in Headless mode</span>
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={cfg.capture_screenshots}
                  onChange={(e) => setCfg({ ...cfg, capture_screenshots: e.target.checked })}
                />
                <span>Capture element &amp; failure screenshots</span>
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={cfg.enable_semantic_similarity}
                  onChange={(e) => setCfg({ ...cfg, enable_semantic_similarity: e.target.checked })}
                />
                <span>Enable semantic similarity (all-MiniLM-L6-v2 / token blend)</span>
              </label>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Similarity Weights &amp; Decision Thresholds</CardTitle>
            <CardDescription>
              Engine automatically normalizes weights (Current sum: {weightSum.toFixed(2)})
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-3 pb-2 border-b">
              <div className="space-y-1">
                <label className="font-medium">Confidence Threshold (0–1)</label>
                <Input
                  type="number"
                  step="0.01"
                  min={0}
                  max={1}
                  value={cfg.threshold.confidence_threshold}
                  onChange={(e) =>
                    setCfg({
                      ...cfg,
                      threshold: { ...cfg.threshold, confidence_threshold: Number(e.target.value) },
                    })
                  }
                />
              </div>
              <div className="space-y-1">
                <label className="font-medium">Ambiguity Margin (0–0.5)</label>
                <Input
                  type="number"
                  step="0.01"
                  min={0}
                  max={0.5}
                  value={cfg.threshold.ambiguity_margin}
                  onChange={(e) =>
                    setCfg({
                      ...cfg,
                      threshold: { ...cfg.threshold, ambiguity_margin: Number(e.target.value) },
                    })
                  }
                />
              </div>
            </div>

            {(
              [
                ["weight_text", "Text Similarity (Jaro-Winkler)"],
                ["weight_class", "CSS Class Similarity (Jaccard)"],
                ["weight_attribute", "HTML Attribute Similarity"],
                ["weight_position", "Position Similarity (Euclidean)"],
                ["weight_parent", "Parent Tag & ID Similarity"],
                ["weight_role", "ARIA Role Similarity"],
                ["weight_semantic", "Semantic Similarity (Optional)"],
              ] as const
            ).map(([key, label]) => (
              <div key={key} className="flex items-center justify-between gap-3">
                <label className="text-muted-foreground flex-1">{label}</label>
                <Input
                  type="number"
                  step="0.05"
                  min={0}
                  max={1}
                  className="w-24 font-mono"
                  value={cfg.threshold[key]}
                  onChange={(e) =>
                    setCfg({
                      ...cfg,
                      threshold: { ...cfg.threshold, [key]: Number(e.target.value) },
                    })
                  }
                />
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </form>
  );
}
