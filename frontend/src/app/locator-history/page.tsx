"use client";

import React, { useCallback, useEffect, useState } from "react";
import { ArrowRight, History, Search } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { useApp } from "@/lib/auth-context";
import { formatDateTime } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState } from "@/components/ui/states";
import type { LocatorHistoryItem } from "@/types";

export default function LocatorHistoryPage() {
  const { selectedProjectId } = useApp();
  const [items, setItems] = useState<LocatorHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (selectedProjectId) params.set("project_id", String(selectedProjectId));
      if (search) params.set("search", search);
      const q = params.toString() ? `?${params.toString()}` : "";
      const data = await apiRequest<LocatorHistoryItem[]>(`/locator-history${q}`);
      setItems(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load locator history");
    } finally {
      setLoading(false);
    }
  }, [selectedProjectId, search]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Locator History</h1>
        <p className="text-xs text-muted-foreground">
          Chronological audit log of every repaired locator and before/after element fingerprint mutation.
        </p>
      </div>

      <div className="relative max-w-md">
        <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder="Search element or locator..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="pl-9"
        />
      </div>

      {loading ? (
        <LoadingState />
      ) : error ? (
        <ErrorState message={error} onRetry={loadHistory} />
      ) : items.length === 0 ? (
        <EmptyState
          icon={History}
          title="No locator changes recorded yet"
          description="Successful self-healing events automatically log locator transitions and updated fingerprints here."
        />
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <Card key={item.id}>
              <CardContent className="p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-sm">{item.element_name}</span>
                    <Badge variant="info">{item.change_reason}</Badge>
                    <Badge variant="success">{(item.confidence_score * 100).toFixed(1)}% match</Badge>
                  </div>
                  <span className="text-xs text-muted-foreground">{formatDateTime(item.created_at)}</span>
                </div>

                <div className="flex flex-wrap items-center gap-2 rounded-md border bg-muted/30 p-2.5 font-mono text-xs">
                  <span className="text-red-400 line-through">{item.previous_locator}</span>
                  <ArrowRight className="h-3.5 w-3.5 text-muted-foreground shrink-0" />
                  <span className="text-emerald-400 font-semibold">{item.new_locator}</span>
                </div>

                <div className="grid grid-cols-1 gap-3 md:grid-cols-2 text-[11px]">
                  <div className="rounded border p-2.5">
                    <div className="font-semibold text-muted-foreground mb-1">Previous Fingerprint</div>
                    <pre className="overflow-auto max-h-32 font-mono text-muted-foreground">
                      {JSON.stringify(
                        {
                          id: item.previous_fingerprint.element_id,
                          classes: item.previous_fingerprint.css_classes,
                          text: item.previous_fingerprint.inner_text,
                          parent: item.previous_fingerprint.parent_id || item.previous_fingerprint.parent_tag,
                        },
                        null,
                        2
                      )}
                    </pre>
                  </div>
                  <div className="rounded border p-2.5">
                    <div className="font-semibold text-muted-foreground mb-1">Updated Fingerprint</div>
                    <pre className="overflow-auto max-h-32 font-mono text-foreground">
                      {JSON.stringify(
                        {
                          id: item.updated_fingerprint.element_id,
                          classes: item.updated_fingerprint.css_classes,
                          text: item.updated_fingerprint.inner_text,
                          parent: item.updated_fingerprint.parent_id || item.updated_fingerprint.parent_tag,
                        },
                        null,
                        2
                      )}
                    </pre>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
