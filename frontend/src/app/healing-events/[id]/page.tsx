"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Check, X } from "lucide-react";
import { toast } from "sonner";
import { apiRequest, artifactUrl } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState, LoadingState } from "@/components/ui/states";
import type { HealingEvent } from "@/types";

export default function HealingEventDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [event, setEvent] = useState<HealingEvent | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadEvent = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiRequest<HealingEvent>(`/healing-events/${id}`);
      setEvent(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load healing event");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadEvent();
  }, [loadEvent]);

  const handleResolve = async (action: "approve" | "reject", replacement?: string) => {
    try {
      const updated = await apiRequest<HealingEvent>(`/healing-events/${id}/resolve`, {
        method: "POST",
        body: JSON.stringify({ action, replacement_locator: replacement }),
      });
      setEvent(updated);
      toast.success(action === "approve" ? "Candidate approved and baseline updated" : "Healing rejected");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Action failed");
    }
  };

  if (loading) return <LoadingState />;
  if (error) return <ErrorState message={error} onRetry={loadEvent} />;
  if (!event) return null;

  const breakdownEntries = Object.entries(event.similarity_breakdown || {}).filter(
    ([k]) => k !== "weights_applied"
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <Link href="/healing-events" className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Healing Events
          </Link>
          <div className="flex flex-wrap items-center gap-2 mt-1">
            <h1 className="text-2xl font-bold tracking-tight">HE-{event.id}: {event.element_name}</h1>
            <Badge variant={statusVariant(event.decision)}>{event.decision}</Badge>
            <Badge variant={statusVariant(event.execution_result)}>{event.execution_result}</Badge>
          </div>
          <p className="text-xs text-muted-foreground mt-0.5">
            {event.project_name} · {event.test_case_name} · {formatDateTime(event.created_at)}
          </p>
        </div>

        {event.decision === "escalated_ambiguous" && (
          <div className="flex items-center gap-2">
            <Button size="sm" variant="outline" onClick={() => handleResolve("reject")}>
              <X className="h-3.5 w-3.5" /> Reject
            </Button>
            <Button size="sm" onClick={() => handleResolve("approve", event.replacement_locator || undefined)}>
              <Check className="h-3.5 w-3.5" /> Approve Top Candidate
            </Button>
          </div>
        )}
      </div>

      {/* Locator Diff & Decision Reason */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Locator Substitution &amp; Decision</CardTitle>
            <CardDescription>Classification: {event.failure_classification}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div className="rounded-md border border-red-500/30 bg-red-500/10 p-3">
              <div className="text-[11px] font-semibold text-red-400">Original Failed Locator</div>
              <code className="mt-1 block break-all">{event.original_locator}</code>
            </div>
            <div className="rounded-md border border-emerald-500/30 bg-emerald-500/10 p-3">
              <div className="text-[11px] font-semibold text-emerald-400">Replacement Locator</div>
              <code className="mt-1 block break-all">{event.replacement_locator || "None selected"}</code>
            </div>
            <div className="rounded-md bg-muted/40 p-3">
              <div className="font-semibold mb-1">Decision Rationale</div>
              <p className="text-muted-foreground">{event.decision_reason}</p>
            </div>
          </CardContent>
        </Card>

        {/* Similarity Breakdown */}
        <Card>
          <CardHeader>
            <CardTitle>Weighted Similarity Breakdown</CardTitle>
            <CardDescription>
              Final Confidence Score: <strong>{(event.confidence_score * 100).toFixed(1)}%</strong>
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {breakdownEntries.length === 0 ? (
              <p className="text-xs text-muted-foreground">No similarity breakdown recorded for this classification.</p>
            ) : (
              breakdownEntries.map(([metric, rawVal]) => {
                const val = typeof rawVal === "number" ? rawVal : 0;
                return (
                  <div key={metric} className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="capitalize">{metric.replace(/_/g, " ")}</span>
                      <span className="font-mono font-medium">{(val * 100).toFixed(1)}%</span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
                      <div
                        className="h-full bg-primary transition-all"
                        style={{ width: `${Math.min(100, Math.max(0, val * 100))}%` }}
                      />
                    </div>
                  </div>
                );
              })
            )}
          </CardContent>
        </Card>
      </div>

      {/* Candidate Ranking */}
      <Card>
        <CardHeader>
          <CardTitle>Ranked DOM Candidates ({event.candidates.length})</CardTitle>
          <CardDescription>Top interactive elements evaluated by the Similarity Engine</CardDescription>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          {event.candidates.length === 0 ? (
            <p className="text-xs text-muted-foreground">No compatible candidates found.</p>
          ) : (
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="pb-2 pr-3 font-medium">Rank</th>
                  <th className="pb-2 pr-3 font-medium">Candidate Locator</th>
                  <th className="pb-2 pr-3 font-medium">Tag</th>
                  <th className="pb-2 pr-3 font-medium">Text</th>
                  <th className="pb-2 pr-3 font-medium">Score</th>
                  <th className="pb-2 font-medium">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {event.candidates.map((c, idx) => (
                  <tr key={idx}>
                    <td className="py-2 pr-3 font-mono">#{idx + 1}</td>
                    <td className="py-2 pr-3 font-mono text-[11px]">{c.locator}</td>
                    <td className="py-2 pr-3 font-mono">&lt;{c.tag_name}&gt;</td>
                    <td className="py-2 pr-3">{c.inner_text || "—"}</td>
                    <td className="py-2 pr-3 font-mono font-semibold">{(c.confidence_score * 100).toFixed(1)}%</td>
                    <td className="py-2">
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => handleResolve("approve", c.locator)}
                      >
                        Select &amp; Heal
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>

      {/* Screenshots */}
      {(event.old_screenshot_path || event.new_screenshot_path) && (
        <Card>
          <CardHeader>
            <CardTitle>Visual Verification</CardTitle>
            <CardDescription>Before (failure state) vs After (healed element)</CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {event.old_screenshot_path && (
              <div>
                <div className="text-xs font-medium text-muted-foreground mb-1">Failure Page Snapshot</div>
                <img
                  src={artifactUrl(event.old_screenshot_path) || ""}
                  alt="Failure state"
                  className="rounded-md border max-h-72 object-contain"
                />
              </div>
            )}
            {event.new_screenshot_path && (
              <div>
                <div className="text-xs font-medium text-muted-foreground mb-1">Healed Element Snapshot</div>
                <img
                  src={artifactUrl(event.new_screenshot_path) || ""}
                  alt="Healed state"
                  className="rounded-md border max-h-72 object-contain"
                />
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
