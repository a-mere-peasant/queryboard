"use client";

import * as React from "react";
import {
  Check,
  FolderKanban,
  Layers,
  Loader2,
  Plus,
  Settings2,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import { useWorkspaceDocuments } from "@/hooks/useDocuments";
import { useWorkspaceGroups } from "@/hooks/useGroups";
import { useCreateWorkspace, useWorkspaces } from "@/hooks/useWorkspaces";
import { ApiError } from "@/lib/api-client";
import { apiRequest } from "@/lib/api-client";
import { cn, formatDate } from "@/lib/utils";
import type { DocumentGroup, Workspace } from "@/types/api";

interface WorkspaceListProps {
  activeWorkspaceId: string | null;
  onSelect: (workspaceId: string) => void;
  onManageDocuments: (workspace: Workspace) => void;
}

export function WorkspaceList({
  activeWorkspaceId,
  onSelect,
  onManageDocuments,
}: WorkspaceListProps) {
  const workspaces = useWorkspaces();
  const createWorkspace = useCreateWorkspace();
  const { toast } = useToast();
  const [name, setName] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) {
      setError("Workspace name is required.");
      return;
    }
    setError(null);
    createWorkspace.mutate(trimmed, {
      onSuccess: (workspace) => {
        setName("");
        onSelect(workspace.id);
        toast({
          title: "Workspace created",
          description: `${workspace.name} is now active.`,
          variant: "success",
        });
      },
      onError: (mutationError) => {
        setError(
          mutationError instanceof ApiError
            ? mutationError.message
            : "Unable to create workspace.",
        );
      },
    });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-foreground">
          Workspaces
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Organize documents into focused knowledge spaces and choose which
          workspace the chat should answer from.
        </p>
      </div>

      <form
        onSubmit={submit}
        className="flex flex-col gap-2 rounded-xl border border-border bg-card p-4 sm:flex-row sm:items-center"
      >
        <div className="flex-1">
          <Input
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="New workspace name"
            maxLength={255}
            disabled={createWorkspace.isPending}
          />
          {error ? (
            <p className="mt-1.5 text-xs text-red-400">{error}</p>
          ) : null}
        </div>
        <Button type="submit" disabled={createWorkspace.isPending}>
          {createWorkspace.isPending ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Plus className="h-4 w-4" />
          )}
          Create workspace
        </Button>
      </form>

      {workspaces.isLoading ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {[0, 1, 2].map((item) => (
            <Skeleton key={item} className="h-44 rounded-xl" />
          ))}
        </div>
      ) : workspaces.data && workspaces.data.length > 0 ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {workspaces.data.map((workspace) => (
            <WorkspaceCard
              key={workspace.id}
              workspace={workspace}
              active={workspace.id === activeWorkspaceId}
              onSelect={() => onSelect(workspace.id)}
              onManageDocuments={() => onManageDocuments(workspace)}
            />
          ))}
        </div>
      ) : (
        <div className="rounded-xl border border-dashed border-border bg-card/40 px-6 py-14 text-center">
          <FolderKanban className="mx-auto h-8 w-8 text-muted-foreground" />
          <p className="mt-3 text-sm font-medium">No workspaces yet</p>
          <p className="mt-1 text-xs text-muted-foreground">
            Create your first workspace above, then link documents to it.
          </p>
        </div>
      )}
    </div>
  );
}

function WorkspaceCard({
  workspace,
  active,
  onSelect,
  onManageDocuments,
}: {
  workspace: Workspace;
  active: boolean;
  onSelect: () => void;
  onManageDocuments: () => void;
}) {
  const documents = useWorkspaceDocuments(workspace.id);
  const items = documents.data ?? [];
  const ready = items.filter((document) => document.status === "ready").length;
  const processing = items.filter(
    (document) => document.status === "processing" || document.status === "uploaded",
  ).length;
  const failed = items.filter((document) => document.status === "failed").length;
  const [cost, setCost] = React.useState<number | null>(null);
  const { data: linkedGroups } = useWorkspaceGroups(workspace.id);

  React.useEffect(() => {
    let cancelled = false;
    apiRequest<{ cost_usd: number }>(`/v1/usage/workspace/${workspace.id}`)
      .then((data) => {
        if (!cancelled) setCost(data.cost_usd ?? 0);
      });
    return () => {
      cancelled = true;
    };
  }, [workspace.id]);

  return (
    <div
      className={cn(
        "flex flex-col rounded-xl border bg-card p-4 transition-colors",
        active ? "border-primary/60 bg-primary/5" : "border-border",
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <div
            className={cn(
              "flex h-9 w-9 shrink-0 items-center justify-center rounded-lg",
              active
                ? "bg-primary/15 text-primary"
                : "bg-secondary text-muted-foreground",
            )}
          >
            <Layers className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-1">
              <p className="truncate text-sm font-semibold text-foreground">
                {workspace.name}
              </p>
              {cost !== null ? (
                <Badge variant="secondary">
                  ${cost.toFixed(4)}
                </Badge>
              ) : null}
            </div>
            <p className="text-[11px] text-muted-foreground">
              Created {formatDate(workspace.created_at)}
            </p>
          </div>
        </div>
        {active ? (
          <Badge>
            <Check className="h-3 w-3" />
            Active
          </Badge>
        ) : null}
      </div>

      <div className="mt-4 grid grid-cols-4 gap-2">
        <Stat label="Ready" value={documents.isLoading ? "—" : ready} tone="success" />
        <Stat
          label="Processing"
          value={documents.isLoading ? "—" : processing}
          tone="warning"
        />
        <Stat label="Failed" value={documents.isLoading ? "—" : failed} tone="destructive" />
        <Stat
          label="Cost"
          value={documents.isLoading ? "—" : cost?.toFixed(4) ?? "—"}
          tone="success"
        />
      </div>

      {linkedGroups?.length && linkedGroups.length > 0 && (
        <div className="mt-3 pt-3 border-t">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            Linked groups
          </h4>
          <div className="mt-2 flex flex-wrap gap-2">
            {linkedGroups.map((group) => (
              <span
                key={group.id}
                className="inline-flex items-center gap-1 rounded-full border border-primary/30 bg-primary/10 px-2 py-0.5 text-[10px] text-primary"
              >
                {group.name}
              </span>
            ))}
          </div>
        </div>
      )}

      <div className="mt-4 flex items-center gap-2">
        <Button
          type="button"
          variant={active ? "secondary" : "default"}
          size="sm"
          className="flex-1"
          onClick={onSelect}
        >
          {active ? "Selected" : "Use workspace"}
        </Button>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={onManageDocuments}
        >
          <Settings2 className="h-3.5 w-3.5" />
          Manage docs
        </Button>
      </div>
    </div>
  );
}

function Stat({
  label,
  value,
  tone,
}: {
  label: string;
  value: number | string;
  tone: "success" | "warning" | "destructive";
}) {
  return (
    <div className="rounded-lg border border-border bg-secondary/30 px-2 py-2 text-center">
      <p
        className={cn(
          "text-base font-semibold",
          tone === "success" && "text-emerald-400",
          tone === "warning" && "text-amber-400",
          tone === "destructive" && "text-red-400",
        )}
      >
        {value}
      </p>
      <p className="text-[10px] uppercase tracking-wide text-muted-foreground">
        {label}
      </p>
    </div>
  );
}
