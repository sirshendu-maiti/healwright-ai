"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Download, Search, Sparkles } from "lucide-react";
import { apiRequest, getStoredToken } from "@/lib/api";
import { useApp } from "@/lib/auth-context";
import { formatDateTime } from "@/lib/utils";
import { Badge, statusVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import type { HealingEvent } from "@/types";

export default function HealingEventsPage() {
  const { selectedProjectId } = useApp();
  const [events, setEvents] = useState<HealingEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [decisionFilter, setDecisionFilter] = useState("");
  const [minConf, setMinConf] = useState("");

  const loadEvents = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (selectedProjectId) params.set("project_id", String(selectedProjectId));
      if (decisionFilter) params.set("decision", decisionFilter);
      if (minConf) params.set("min_confidence", minConf);
      if (search) params.set("search", search);
      const q = params.toString() ? `?${params.toString()}` : "";
      const list = await apiRequest<HealingEvent[]>(`/healing-events${q}`);
      setEvents(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load healing events");
    } finally {
      setLoading(false);
    }
  }, [selectedProjectId, decisionFilter, minConf, search]);

  useEffect(() => {
    loadEvents();
  }, [loadEvents]);

  const handleExportCsv = async () => {
    const apiBase = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api";
    const token = getStoredToken();
    const res = await fetch(
      `${apiBase}/healing-events/export${selectedProjectId ? `?project_id=${selectedProjectId}` : ""}`,
      { headers: token ? { Authorization: `Bearer ${token}` } : {} }
    );
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "healing_events.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Healing Events</h1>
          <p className="text-xs text-muted-foreground">
            Audit locator failures, similarity scores, decision logic, and candidate rankings.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={handleExportCsv}>
          <Download className="h-3.5 w-3.5" /> Export CSV
        </Button>
      </div>

      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px] max-w-md">
          <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search element or locator..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-9"
          />
        </div>
        <Select value={decisionFilter} onChange={(e) => setDecisionFilter(e.target.value)} className="w-48">
          <option value="">All Decisions</option>
          <option value="auto_healed">Auto Healed</option>
          <option value="escalated_ambiguous">Escalated (Ambiguous)</option>
          <option value="rejected_low_confidence">Rejected (Low Conf)</option>
          <option value="unhealed_no_candidates">Unhealed (No Candidates)</option>
          <option value="not_eligible">Not Eligible</option>
        </Select>
        <Select value={minConf} onChange={(e) => setMinConf(e.target.value)} className="w-40">
          <option value="">Any Confidence</option>
          <option value="0.75">&ge; 75%</option>
          <option value="0.85">&ge; 85%</option>
          <option value="0.95">&ge; 95%</option>
        </Select>
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadEvents} />
      ) : events.length === 0 ? (
        <EmptyState
          icon={Sparkles}
          title="No healing events recorded"
          description="When Playwright encounters a broken locator during Healing mode, full telemetry appears here."
        />
      ) : (
        <Card>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b bg-muted/40 text-left text-muted-foreground">
                  <th className="p-3 font-medium">ID</th>
                  <th className="p-3 font-medium">Element</th>
                  <th className="p-3 font-medium">Original Locator</th>
                  <th className="p-3 font-medium">Replacement</th>
                  <th className="p-3 font-medium">Confidence</th>
                  <th className="p-3 font-medium">Decision</th>
                  <th className="p-3 font-medium">Retry Result</th>
                  <th className="p-3 font-medium">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {events.map((ev) => (
                  <tr key={ev.id} className="hover:bg-accent/50">
                    <td className="p-3 font-mono">
                      <Link href={`/healing-events/${ev.id}`} className="text-primary hover:underline">
                        HE-{ev.id}
                      </Link>
                    </td>
                    <td className="p-3">
                      <Link href={`/healing-events/${ev.id}`} className="font-medium hover:underline">
                        {ev.element_name}
                      </Link>
                      <div className="text-[11px] text-muted-foreground">
                        {ev.project_name} · {ev.test_case_name}
                      </div>
                    </td>
                    <td className="p-3 font-mono text-[11px] text-red-400 max-w-[160px] truncate">
                      {ev.original_locator}
                    </td>
                    <td className="p-3 font-mono text-[11px] text-emerald-400 max-w-[160px] truncate">
                      {ev.replacement_locator || "—"}
                    </td>
                    <td className="p-3 font-mono font-semibold">
                      {(ev.confidence_score * 100).toFixed(1)}%
                    </td>
                    <td className="p-3">
                      <Badge variant={statusVariant(ev.decision)}>{ev.decision}</Badge>
                    </td>
                    <td className="p-3">
                      <Badge variant={statusVariant(ev.execution_result)}>{ev.execution_result}</Badge>
                    </td>
                    <td className="p-3 text-muted-foreground">{formatDateTime(ev.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
