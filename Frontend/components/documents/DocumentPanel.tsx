"use client";

import * as React from "react";
import { FileSearch, FileText } from "lucide-react";

import { DocumentList } from "@/components/documents/DocumentList";
import { DocumentViewer } from "@/components/documents/DocumentViewer";
import { Uploader } from "@/components/documents/Uploader";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { DocumentRead } from "@/types/api";

export interface DocumentViewTarget {
  documentId: string;
  filename: string;
  page: number;
  nonce: number;
}

interface DocumentPanelProps {
  documents: DocumentRead[];
  isLoading: boolean;
  target: DocumentViewTarget | null;
  onClose: () => void;
}

export function DocumentPanel({
  documents,
  isLoading,
  target,
  onClose,
}: DocumentPanelProps) {
  const [viewTarget, setViewTarget] = React.useState<DocumentViewTarget | null>(
    target,
  );

  React.useEffect(() => {
    if (target) setViewTarget(target);
  }, [target]);

  const selectedDocument = viewTarget
    ? documents.find((document) => document.id === viewTarget.documentId)
    : undefined;

  return (
    <div className="min-w-0 space-y-4">
      <Uploader />
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold text-foreground">
            Document repository
          </h2>
          <p className="text-xs text-muted-foreground">
            {documents.length} document{documents.length === 1 ? "" : "s"}
          </p>
        </div>
      </div>
      <DocumentList
        documents={documents}
        isLoading={isLoading}
        selectedId={viewTarget?.documentId ?? null}
        onSelect={(document) =>
          setViewTarget({
            documentId: document.id,
            filename: document.filename,
            page: 1,
            nonce: Date.now(),
          })
        }
        onDeleted={(documentId) => {
          if (viewTarget?.documentId === documentId) {
            setViewTarget(null);
          }
        }}
      />

      <Dialog
        open={Boolean(viewTarget)}
        onOpenChange={(open) => {
          if (!open) {
            setViewTarget(null);
            onClose();
          }
        }}
      >
        <DialogContent className="p-0 max-w-[92vw] w-full md:max-w-[1400px]">
          {viewTarget && selectedDocument ? (
            <DocumentViewer
              documentId={viewTarget.documentId}
              filename={viewTarget.filename}
              contentType={selectedDocument.content_type}
              initialPage={viewTarget.page}
              pageCount={selectedDocument.page_count ?? null}
              nonce={viewTarget.nonce}
            />
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}
