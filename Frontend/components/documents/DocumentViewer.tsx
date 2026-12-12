"use client";

import * as React from "react";
import {
  ChevronLeft,
  ChevronRight,
  Download,
  ExternalLink,
  FileText,
  Presentation,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { documentFileUrl } from "@/lib/api-client";
import {
  documentKind,
  documentKindLabel,
  documentLocationUnit,
  supportsInlinePreview,
} from "@/lib/documents";
import { cn } from "@/lib/utils";

interface DocumentViewerProps {
  documentId: string;
  filename: string;
  contentType: string;
  initialPage: number;
  pageCount: number | null;
  nonce: number;
}

export function DocumentViewer({
  documentId,
  filename,
  contentType,
  initialPage,
  pageCount,
  nonce,
}: DocumentViewerProps) {
  const kind = documentKind(contentType, filename);
  const inlinePreview = supportsInlinePreview(kind);
  const unit = documentLocationUnit(kind);
  const unitLabel = unit === "slide" ? "Slide" : "Page";
  const formatLabel = documentKindLabel(kind);
  const [page, setPage] = React.useState(Math.max(1, initialPage));

  React.useEffect(() => {
    setPage(Math.max(1, initialPage));
  }, [documentId, initialPage, nonce]);

  const maxPage = pageCount && pageCount > 0 ? pageCount : 9999;
  const fileUrl = documentFileUrl(documentId);
  const viewerUrl = `${fileUrl}?view=${nonce}#page=${page}&zoom=page-width`;

  const changePage = (next: number) => {
    setPage(Math.min(maxPage, Math.max(1, next)));
  };

  return (
    <div className="overflow-hidden rounded-xl border border-border bg-card">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border bg-secondary/30 px-3 py-2.5">
        <div className="flex min-w-0 items-center gap-2">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
            {kind === "pptx" ? (
              <Presentation className="h-4 w-4" />
            ) : (
              <FileText className="h-4 w-4" />
            )}
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-medium text-foreground">
              {filename}
            </p>
            <p className="text-[11px] text-muted-foreground">
              {inlinePreview ? "Inline PDF preview" : `${formatLabel} document`}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-1">
          {inlinePreview ? (
            <>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                onClick={() => changePage(page - 1)}
                disabled={page <= 1}
                title={unit === "slide" ? "Previous slide" : "Previous page"}
              >
                <ChevronLeft className="h-4 w-4" />
              </Button>
              <span
                className={cn(
                  "min-w-[88px] rounded-md border border-border bg-background px-2 py-1 text-center text-xs text-muted-foreground",
                )}
              >
                {unitLabel} {page}
                {pageCount ? ` of ${pageCount}` : ""}
              </span>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                onClick={() => changePage(page + 1)}
                disabled={Boolean(pageCount) && page >= maxPage}
                title={unit === "slide" ? "Next slide" : "Next page"}
              >
                <ChevronRight className="h-4 w-4" />
              </Button>
            </>
          ) : pageCount ? (
            <span className="rounded-md border border-border bg-background px-2 py-1 text-xs text-muted-foreground">
              {unitLabel} {Math.min(page, maxPage)} of {pageCount}
            </span>
          ) : null}
          <a
            href={fileUrl}
            download={filename}
            className="inline-flex h-9 w-9 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground"
            title={`Download ${formatLabel}`}
          >
            <Download className="h-4 w-4" />
          </a>
          <a
            href={fileUrl}
            target="_blank"
            rel="noreferrer"
            className="inline-flex h-9 w-9 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground"
            title={`Open ${formatLabel} in a new tab`}
          >
            <ExternalLink className="h-4 w-4" />
          </a>
        </div>
      </div>

      {inlinePreview ? (
        <iframe
          key={documentId}
          src={viewerUrl}
          title={`${filename} PDF viewer`}
          className="h-[68vh] min-h-[520px] w-full bg-[#151518]"
        />
      ) : (
        <div className="flex h-[68vh] min-h-[520px] w-full flex-col items-center justify-center gap-4 px-6 text-center">
          <div className="flex h-14 w-14 items-center justify-center rounded-full bg-primary/10 text-primary">
            {kind === "pptx" ? (
              <Presentation className="h-6 w-6" />
            ) : (
              <FileText className="h-6 w-6" />
            )}
          </div>
          <div>
            <p className="text-sm font-medium text-foreground">
              {formatLabel} preview
            </p>
            <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-muted-foreground">
              Inline rendering is available for PDFs only. This{" "}
              {formatLabel} file is still indexed for chat, so answers and
              citations reference its content.
            </p>
            {pageCount ? (
              <p className="mt-2 text-xs text-muted-foreground">
                Citation location: {unitLabel} {Math.min(page, maxPage)} of{" "}
                {pageCount}
              </p>
            ) : null}
          </div>
          <div className="flex flex-wrap justify-center gap-2">
            <Button asChild>
              <a href={fileUrl} download={filename}>
                <Download className="h-4 w-4" />
                Download {formatLabel}
              </a>
            </Button>
            <Button asChild variant="outline">
              <a href={fileUrl} target="_blank" rel="noreferrer">
                <ExternalLink className="h-4 w-4" />
                Open in new tab
              </a>
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
