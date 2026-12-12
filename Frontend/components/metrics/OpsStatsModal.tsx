"use client";

import * as React from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock3,
  CreditCard,
  FileStack,
  Layers,
  Loader2,
  RefreshCw,
  XCircle,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useOpsStats } from "@/hooks/useOpsStats";
import { apiRequest } from "@/lib/api-client";
import { cn } from "@/lib/utils";

export function OpsStatsModal() {
  const stats = useOpsStats(true);
  const [globalCost, setGlobalCost] = React.useState<number | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    apiRequest<{ cost_usd: number }>("/v1/usage/global").then((data) => {
      if (!cancelled) setGlobalCost(data.cost_usd ?? 0);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-foreground">
            Processing Status and Metrics
          </h1>
          <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
            Real-time ingestion queue health, document totals, and all-time
            processing reliability.
          </p>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => stats.refetch()}
          disabled={stats.isFetching}
        >
          {stats.isFetching ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <RefreshCw className="h-3.5 w-3.5" />
          )}
          Refresh
        </Button>
      </div>

      {stats.isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[0, 1, 2, 3].map((item) => (
            <Skeleton key={item} className="h-28 rounded-xl" />
          ))}
        </div>
      ) : stats.isError || !stats.data ? (
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-6 text-center">
          <AlertTriangle className="mx-auto h-6 w-6 text-red-400" />
          <p className="mt-2 text-sm font-medium text-red-200">
            Metrics are unavailable
          </p>
          <p className="mt-1 text-xs text-red-300/80">
            The backend did not return `/v1/ops/stats`.
          </p>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="mt-3"
            onClick={() => stats.refetch()}
          >
            Try again
          </Button>
        </div>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard
              icon={<FileStack className="h-4 w-4" />}
              label="Total documents"
              value={stats.data.documents.total}
              hint={`${stats.data.documents.by_status.ready} ready`}
            />
            <MetricCard
              icon={<CheckCircle2 className="h-4 w-4" />}
              label="Ready"
              value={stats.data.documents.by_status.ready}
              tone="success"
              hint="Available for retrieval"
            />
            <MetricCard
              icon={<Clock3 className="h-4 w-4" />}
              label="Processing"
              value={
                stats.data.documents.by_status.processing +
                stats.data.documents.by_status.uploaded
              }
              tone="warning"
              hint={`${stats.data.processing_metrics.active_jobs} active jobs`}
            />
            <MetricCard
              icon={<XCircle className="h-4 w-4" />}
              label="Failed"
              value={stats.data.documents.by_status.failed}
              tone="destructive"
              hint="Needs attention"
            />
            {globalCost !== null && (
              <MetricCard
                icon={<CreditCard className="h-4 w-4" />}
                label="Total cost"
                value={globalCost}
                hint="All-time chat spend"
              />
            )}
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <div className="rounded-xl border border-border bg-card p-5 lg:col-span-2">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-semibold">Ingestion volume</h2>
                  <p className="mt-1 text-xs text-muted-foreground">
                    Pages, slides, and chunks currently indexed across the
                    repository.
                  </p>
                </div>
                <Layers className="h-4 w-4 text-primary" />
              </div>
              <div className="mt-5 grid grid-cols-2 gap-4">
                <div className="rounded-lg border border-border bg-secondary/30 p-4">
                  <p className="text-2xl font-semibold tabular-nums">
                    {stats.data.documents.total_pages.toLocaleString()}
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    Total pages / slides
                  </p>
                </div>
                <div className="rounded-lg border border-border bg-secondary/30 p-4">
                  <p className="text-2xl font-semibold tabular-nums">
                    {stats.data.documents.total_chunks.toLocaleString()}
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">
                    Total chunks
                  </p>
                </div>
              </div>
              <div className="mt-4 flex flex-wrap gap-2">
                <Badge variant="info">
                  Uploaded {stats.data.documents.by_status.uploaded}
                </Badge>
                <Badge variant="warning">
                  Processing {stats.data.documents.by_status.processing}
                </Badge>
                <Badge variant="success">
                  Ready {stats.data.documents.by_status.ready}
                </Badge>
                <Badge variant="destructive">
                  Failed {stats.data.documents.by_status.failed}
                </Badge>
              </div>
            </div>

            <div className="rounded-xl border border-border bg-card p-5">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-semibold">Worker queue</h2>
                  <p className="mt-1 text-xs text-muted-foreground">
                    Current ingestion workload.
                  </p>
                </div>
                <Activity className="h-4 w-4 text-primary" />
              </div>
              <p className="mt-5 text-4xl font-semibold tabular-nums text-primary">
                {stats.data.processing_metrics.active_jobs}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">Active jobs</p>
              <p className="mt-4 text-[11px] leading-relaxed text-muted-foreground">
                Each worker attempt, including retries, is recorded in the
                processing ledger.
              </p>
            </div>
          </div>

          <div className="rounded-xl border border-border bg-card p-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="text-sm font-semibold">Processing reliability</h2>
                <p className="mt-1 text-xs text-muted-foreground">
                  All-time worker outcomes. Historical runs are retained even
                  after a document is deleted.
                </p>
              </div>
              <Badge
                variant={
                  stats.data.processing_metrics.failure_rate > 20
                    ? "destructive"
                    : stats.data.processing_metrics.failure_rate > 5
                      ? "warning"
                      : "success"
                }
              >
                {stats.data.processing_metrics.failure_rate.toFixed(2)}% failure
                rate
              </Badge>
            </div>

            <div className="mt-5 grid gap-4 sm:grid-cols-3">
              <Outcome
                label="All-time processed"
                value={stats.data.processing_metrics.all_time_processed}
                tone="success"
              />
              <Outcome
                label="All-time failed"
                value={stats.data.processing_metrics.all_time_failed}
                tone="destructive"
              />
              <Outcome
                label="Failure rate"
                value={`${stats.data.processing_metrics.failure_rate.toFixed(2)}%`}
                tone="warning"
              />
            </div>

            <div className="mt-4">
              <div className="h-2 overflow-hidden rounded-full bg-secondary">
                <div
                  className={cn(
                    "h-full rounded-full transition-all",
                    stats.data.processing_metrics.failure_rate > 20
                      ? "bg-red-500"
                      : stats.data.processing_metrics.failure_rate > 5
                        ? "bg-amber-500"
                        : "bg-emerald-500",
                  )}
                  style={{
                    width: `${Math.min(
                      100,
                      Math.max(
                        stats.data.processing_metrics.failure_rate,
                        0.5,
                      ),
                    )}%`,
                  }}
                />
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

function MetricCard({
  icon,
  label,
  value,
  hint,
  tone = "default",
}: {
  icon: React.ReactNode;
  label: string;
  value: number;
  hint: string;
  tone?: "default" | "success" | "warning" | "destructive";
}) {
  return (
    <div className="rounded-xl border border-border bg-card p-4">
      <div className="flex items-center justify-between">
        <p className="text-xs font-medium text-muted-foreground">{label}</p>
        <span
          className={cn(
            "flex h-7 w-7 items-center justify-center rounded-lg",
            tone === "success" && "bg-emerald-500/10 text-emerald-400",
            tone === "warning" && "bg-amber-500/10 text-amber-400",
            tone === "destructive" && "bg-red-500/10 text-red-400",
            tone === "default" && "bg-primary/10 text-primary",
          )}
        >
          {icon}
        </span>
      </div>
      <p className="mt-3 text-2xl font-semibold tabular-nums">
        {value.toLocaleString()}
      </p>
      <p className="mt-1 text-[11px] text-muted-foreground">{hint}</p>
    </div>
  );
}

function Outcome({
  label,
  value,
  tone,
}: {
  label: string;
  value: number | string;
  tone: "success" | "warning" | "destructive";
}) {
  return (
    <div className="rounded-lg border border-border bg-secondary/30 p-4">
      <p
        className={cn(
          "text-xl font-semibold tabular-nums",
          tone === "success" && "text-emerald-400",
          tone === "warning" && "text-amber-400",
          tone === "destructive" && "text-red-400",
        )}
      >
        {typeof value === "number" ? value.toLocaleString() : value}
      </p>
      <p className="mt-1 text-xs text-muted-foreground">{label}</p>
    </div>
  );
}
