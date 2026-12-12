"use client";

import * as React from "react";
import {
  Eye,
  FileText,
  Loader2,
  RotateCcw,
  Sparkles,
  Trash2,
} from "lucide-react";

import { StatusBadge } from "@/components/documents/StatusBadge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import { useDeleteDocument, useGenerateDocumentSummary, useReprocessDocument } from "@/hooks/useDocuments";
import { ApiError } from "@/lib/api-client";
import {
  documentKind,
  formatDocumentCount,
} from "@/lib/documents";
import { cn, formatBytes, formatDate } from "@/lib/utils";
import type { DocumentRead } from "@/types/api";

interface DocumentListProps {
  documents: DocumentRead[];
  isLoading: boolean;
  selectedId: string | null;
  onSelect: (document: DocumentRead) => void;
  onDeleted: (documentId: string) => void;
}

export function DocumentList({
  documents,
  isLoading,
  selectedId,
  onSelect,
  onDeleted,
}: DocumentListProps) {
  const reprocess = useReprocessDocument();
  const remove = useDeleteDocument();
  const summarize = useGenerateDocumentSummary();
  const { toast } = useToast();
  const [deleteTarget, setDeleteTarget] = React.useState<DocumentRead | null>(null);

  const handleReprocess = (document: DocumentRead) => {
    reprocess.mutate(document.id, {
      onSuccess: () => {
        toast({
          title: "Reprocessing started",
          description: `${document.filename} was queued again.`,
          variant: "default",
        });
      },
      onError: (error) => {
        toast({
          title: "Reprocess failed",
          description:
            error instanceof ApiError ? error.message : "Please try again.",
          variant: "destructive",
        });
      },
    });
  };

  const handleDelete = () => {
    if (!deleteTarget) return;
    const target = deleteTarget;
    remove.mutate(target.id, {
      onSuccess: () => {
        toast({
          title: "Document deleted",
          description: `${target.filename} was permanently removed.`,
          variant: "success",
        });
        setDeleteTarget(null);
        onDeleted(target.id);
      },
      onError: (error) => {
        toast({
          title: "Delete failed",
          description:
            error instanceof ApiError ? error.message : "Please try again.",
          variant: "destructive",
        });
      },
    });
  };

  if (isLoading) {
    return (
      <div className="space-y-2">
        {[0, 1, 2, 3].map((item) => (
          <Skeleton key={item} className="h-24 w-full rounded-xl" />
        ))}
      </div>
    );
  }

  if (documents.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card/40 px-6 py-14 text-center">
        <FileText className="h-8 w-8 text-muted-foreground" />
        <p className="mt-3 text-sm font-medium text-foreground">
          No documents yet
        </p>
        <p className="mt-1 max-w-xs text-xs text-muted-foreground">
          Upload a PDF, DOCX, or PPTX above to start ingestion. Ready documents
          can be linked to workspaces and queried in chat.
        </p>
      </div>
    );
  }

  return (
    <>
      <div className="space-y-2">
        {documents.map((document) => {
          const selected = selectedId === document.id;
          const kind = documentKind(document.content_type, document.filename);
          const reprocessing =
            reprocess.isPending && reprocess.variables === document.id;
          const canReprocess =
            document.status === "failed" || document.status === "uploaded";
          return (
            <div
              key={document.id}
              className={cn(
                "group rounded-xl border bg-card p-3 transition-colors",
                selected
                  ? "border-primary/60 bg-primary/5"
                  : "border-border hover:border-border/80 hover:bg-secondary/20",
              )}
            >
              <div className="flex items-start gap-3">
                <button
                  type="button"
                  onClick={() => onSelect(document)}
                  className="flex min-w-0 flex-1 items-start gap-3 text-left"
                >
                  <div
                    className={cn(
                      "mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg",
                      selected
                        ? "bg-primary/15 text-primary"
                        : "bg-secondary text-muted-foreground",
                    )}
                  >
                    <FileText className="h-4 w-4" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="truncate text-sm font-medium text-foreground">
                        {document.filename}
                      </p>
                      <StatusBadge status={document.status} />
                    </div>
                    <p className="mt-1 truncate text-[11px] text-muted-foreground">
                      {formatBytes(document.size_bytes)} ·{" "}
                      {formatDate(document.created_at)}
                    </p>
                    <p className="mt-1 text-[11px] text-muted-foreground">
                      {formatDocumentCount(kind, document.page_count)} ·{" "}
                      {document.chunk_count ?? "—"} chunks
                    </p>
                    {document.status === "ready" && document.summary ? (
                      <div className="mt-2 rounded-lg border border-border/50 bg-muted/50 p-2">
                        <div className="flex items-center gap-1.5 mb-1">
                          <FileText className="h-3 w-3 text-muted-foreground" />
                          <span className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                            Summary
                          </span>
                        </div>
                        <p className="text-[11px] leading-relaxed text-foreground line-clamp-4">
                          {document.summary}
                        </p>
                      </div>
                    ) : null}
                    {document.error ? (
                      <p className="mt-1 line-clamp-2 text-[11px] text-red-400">
                        {document.error}
                      </p>
                    ) : null}
                  </div>
                </button>

                <div className="flex shrink-0 items-center gap-1">
                  {reprocessing ? (
                    <Loader2 className="h-4 w-4 animate-spin text-primary" />
                  ) : (
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      onClick={() => onSelect(document)}
                      title="Open document"
                    >
                      <Eye className="h-4 w-4" />
                    </Button>
                  )}
                  {canReprocess ? (
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      disabled={reprocessing}
                      onClick={() => handleReprocess(document)}
                      title="Reprocess document"
                    >
                      <RotateCcw className="h-4 w-4" />
                    </Button>
                  ) : null}
                  {document.status === "ready" && !document.summary ? (
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      disabled={summarize.isPending}
                      onClick={() => {
                        summarize.mutate(document.id, {
                          onSuccess: () => {
                            toast({
                              title: "Summary started",
                              description: `${document.filename} was queued for summarization.`,
                              variant: "default",
                            });
                          },
                          onError: (error) => {
                            toast({
                              title: "Summary failed",
                              description:
                                error instanceof ApiError ? error.message : "Please try again.",
                              variant: "destructive",
                            });
                          },
                        });
                      }}
                      title="Generate summary"
                    >
                      {summarize.isPending ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Sparkles className="h-3.5 w-3.5" />
                      )}
                    </Button>
                  ) : null}
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="hover:text-red-400"
                    onClick={() => setDeleteTarget(document)}
                    title="Delete document"
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      <Dialog
        open={Boolean(deleteTarget)}
        onOpenChange={(open) => {
          if (!open) setDeleteTarget(null);
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete document?</DialogTitle>
            <DialogDescription>
              {deleteTarget
                ? `"${deleteTarget.filename}" and all of its indexed chunks will be permanently removed. This action cannot be undone.`
                : "This document will be permanently removed."}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={() => setDeleteTarget(null)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="destructive"
              disabled={remove.isPending}
              onClick={handleDelete}
            >
              {remove.isPending ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Trash2 className="h-4 w-4" />
              )}
              Delete permanently
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
