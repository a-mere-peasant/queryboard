"use client";

import { Activity, Database, Server } from "lucide-react";

import { useHealth } from "@/hooks/useHealth";
import { cn } from "@/lib/utils";

interface HeaderProps {
  activeWorkspaceName: string | null;
}

export function Header({ activeWorkspaceName }: HeaderProps) {
  const health = useHealth();
  const healthy = health.data?.ok ?? false;
  const checks = health.data?.data?.checks ?? {};
  const details = Object.entries(checks)
    .map(([name, check]) => `${name}: ${check.status}`)
    .join(" · ");

  return (
    <header className="flex h-16 shrink-0 items-center justify-between gap-4 border-b border-border bg-background/80 px-4 backdrop-blur md:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary text-primary-foreground md:hidden">
          <Database className="h-4 w-4" />
        </div>
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold text-foreground">
            Document QueryBoard
          </p>
          <p className="truncate text-xs text-muted-foreground">
            {activeWorkspaceName
              ? `Active workspace · ${activeWorkspaceName}`
              : "Select a workspace to begin"}
          </p>
        </div>
      </div>

      <div
        className="flex shrink-0 items-center gap-2 rounded-full border border-border bg-card px-3 py-1.5"
        title={details || "Checking backend readiness"}
      >
        <span className="relative flex h-2 w-2">
          <span
            className={cn(
              "absolute inline-flex h-full w-full rounded-full opacity-60",
              healthy ? "animate-ping bg-emerald-400" : "bg-red-400",
            )}
          />
          <span
            className={cn(
              "relative inline-flex h-2 w-2 rounded-full",
              healthy ? "bg-emerald-400" : "bg-red-400",
            )}
          />
        </span>
        <span className="hidden text-xs font-medium text-muted-foreground sm:inline">
          {health.isLoading
            ? "Checking system"
            : healthy
              ? "System healthy"
              : "System degraded"}
        </span>
        {healthy ? (
          <Activity className="h-3.5 w-3.5 text-emerald-400 sm:hidden" />
        ) : (
          <Server className="h-3.5 w-3.5 text-red-400 sm:hidden" />
        )}
      </div>
    </header>
  );
}
