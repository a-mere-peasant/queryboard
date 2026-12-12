"use client";

import * as React from "react";
import {
  Check,
  FileText,
  Link2,
  Loader2,
  Search,
  Unlink,
} from "lucide-react";

import { StatusBadge } from "@/components/documents/StatusBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import { useDocuments, useWorkspaceDocuments } from "@/hooks/useDocuments";
import {
  useAddDocumentToWorkspace,
  useRemoveDocumentFromWorkspace,
} from "@/hooks/useWorkspaces";
import { ApiError } from "@/lib/api-client";
import { cn, formatBytes } from "@/lib/utils";
import type { Workspace } from "@/types/api";

interface DocLinkManagerProps {
  workspace: Workspace;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function DocLinkManager({
  workspace,
  open,
  onOpenChange,
}: DocLinkManagerProps) {
  const documents = useDocuments();
  const linkedDocuments = useWorkspaceDocuments(workspace.id);
  const addDocument = useAddDocumentToWorkspace(workspace.id);
  const removeDocument = useRemoveDocumentFromWorkspace(workspace.id);
  const { toast } = useToast();
  const [search, setSearch] = React.useState("");
  const [pendingId, setPendingId] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!open) {
      setSearch("");
      setPendingId(null);
    }
  }, [open]);

  const linkedIds = new Set((linkedDocuments.data ?? []).map((item) => item.id));
  const query = search.trim().toLowerCase();
  const filtered = (documents.data ?? []).filter((document) =>
    document.filename.toLowerCase().includes(query),
  );
  const readyLinked = (linkedDocuments.data ?? []).filter(
    (document) => document.status === "ready",
  ).length;

  const toggleLink = (documentId: string, linked: boolean) => {
    setPendingId(documentId);
    const mutation = linked ? removeDocument : addDocument;
    mutation.mutate(documentId, {
      onSuccess: () => {
        toast({
          title: linked ? "Document unlinked" : "Document linked",
          description: linked
            ? "The document remains in the global repository."
            : "The document is now available to this workspace's chat.",
          variant: "success",
        });
      },
      onError: (error) => {
        toast({
          title: linked ? "Unlink failed" : "Link failed",
          description:
            error instanceof ApiError ? error.message : "Please try again.",
          variant: "destructive",
        });
      },
      onSettled: () => setPendingId(null),
    });
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-3xl">
        <DialogHeader>
          <DialogTitle>Manage workspace documents</DialogTitle>
          <DialogDescription>
            Link repository documents to{" "}
            <span className="font-medium text-foreground">{workspace.name}</span>.
            Only `ready` documents are used for retrieval.
          </DialogDescription>
        </DialogHeader>

        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="success">{readyLinked} ready</Badge>
          <Badge variant="secondary">
            {linkedIds.size} linked total
          </Badge>
          <Badge variant="outline">Maximum 200 documents</Badge>
        </div>

        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search repository documents…"
            className="pl-9"
          />
        </div>

        <div className="max-h-[50vh] space-y-2 overflow-y-auto pr-1">
          {documents.isLoading || linkedDocuments.isLoading ? (
            [0, 1, 2].map((item) => (
              <Skeleton key={item} className="h-16 rounded-lg" />
            ))
          ) : filtered.length === 0 ? (
            <div className="rounded-lg border border-dashed border-border px-4 py-10 text-center">
              <FileText className="mx-auto h-6 w-6 text-muted-foreground" />
              <p className="mt-2 text-sm font-medium">
                {documents.data?.length === 0
                  ? "No documents in the repository"
                  : "No documents match your search"}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                {documents.data?.length === 0
                  ? "Upload documents from the Documents view first."
                  : "Try a different filename."}
              </p>
            </div>
          ) : (
            filtered.map((document) => {
              const linked = linkedIds.has(document.id);
              const pending = pendingId === document.id;
              return (
                <div
                  key={document.id}
                  className={cn(
                    "flex items-center gap-3 rounded-lg border p-3 transition-colors",
                    linked
                      ? "border-primary/40 bg-primary/5"
                      : "border-border bg-secondary/20",
                  )}
                >
                  <div
                    className={cn(
                      "flex h-9 w-9 shrink-0 items-center justify-center rounded-lg",
                      linked
                        ? "bg-primary/15 text-primary"
                        : "bg-secondary text-muted-foreground",
                    )}
                  >
                    {linked ? (
                      <Check className="h-4 w-4" />
                    ) : (
                      <FileText className="h-4 w-4" />
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="truncate text-sm font-medium">
                        {document.filename}
                      </p>
                      <StatusBadge status={document.status} />
                    </div>
                    <p className="mt-0.5 text-[11px] text-muted-foreground">
                      {formatBytes(document.size_bytes)} ·{" "}
                      {document.page_count ?? "—"} pages ·{" "}
                      {document.chunk_count ?? "—"} chunks
                    </p>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant={linked ? "outline" : "default"}
                    disabled={pending}
                    onClick={() => toggleLink(document.id, linked)}
                  >
                    {pending ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : linked ? (
                      <Unlink className="h-3.5 w-3.5" />
                    ) : (
                      <Link2 className="h-3.5 w-3.5" />
                    )}
                    {linked ? "Unlink" : "Link"}
                  </Button>
                </div>
              );
            })
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}
