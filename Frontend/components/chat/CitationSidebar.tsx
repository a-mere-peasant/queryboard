"use client";

import * as React from "react";
import {
  ArrowUpRight,
  FileText,
  Hash,
  Layers,
  MapPin,
  X,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  documentKind,
  documentLocationLabel,
  documentLocationUnit,
} from "@/lib/documents";
import { chunkIndexFromId } from "@/lib/utils";
import type { Citation } from "@/types/api";

interface CitationSidebarProps {
  citation: Citation | null;
  onClose: () => void;
  onJump: (citation: Citation) => void;
}

export function CitationSidebar({
  citation,
  onClose,
  onJump,
}: CitationSidebarProps) {
  React.useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    if (citation) {
      document.addEventListener("keydown", onKeyDown);
      return () => document.removeEventListener("keydown", onKeyDown);
    }
  }, [citation, onClose]);

  if (!citation) return null;

  const kind = documentKind(null, citation.filename);
  const unit = documentLocationUnit(kind);
  const unitLabel = unit === "slide" ? "Slide" : "Page";

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <button
        type="button"
        aria-label="Close citation sidebar"
        className="absolute inset-0 bg-black/60 backdrop-blur-sm animate-fade-in"
        onClick={onClose}
      />
      <aside className="relative flex h-full w-full max-w-md flex-col border-l border-border bg-[#0d0d10] shadow-2xl animate-slide-in-right">
        <div className="flex items-start justify-between border-b border-border p-5">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-primary">
              Source citation
            </p>
            <h2 className="mt-1 text-base font-semibold text-foreground">
              Source [{citation.number}]
            </h2>
          </div>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={onClose}
            aria-label="Close citation sidebar"
          >
            <X className="h-4 w-4" />
          </Button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-5">
          <div className="flex items-start gap-3 rounded-xl border border-border bg-card p-4">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
              <FileText className="h-5 w-5" />
            </div>
            <div className="min-w-0">
              <p className="break-words text-sm font-medium text-foreground">
                {citation.filename}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                {documentLocationLabel(kind, citation.page)}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <MetaCard
              icon={<MapPin className="h-3.5 w-3.5" />}
              label={unitLabel}
              value={citation.page ? String(citation.page) : "—"}
            />
            <MetaCard
              icon={<Layers className="h-3.5 w-3.5" />}
              label="Chunk index"
              value={chunkIndexFromId(citation.chunk_id)}
            />
          </div>

          <div>
            <p className="mb-1.5 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
              <Hash className="h-3 w-3" />
              Chunk ID
            </p>
            <p className="break-all rounded-lg border border-border bg-secondary/40 px-3 py-2 font-mono text-[11px] text-muted-foreground">
              {citation.chunk_id}
            </p>
          </div>

          <div>
            <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
              Retrieved snippet
            </p>
            <blockquote className="rounded-lg border border-border bg-card p-4 text-xs leading-relaxed text-muted-foreground">
              {citation.snippet}
            </blockquote>
          </div>

          <p className="text-[11px] leading-relaxed text-muted-foreground">
            Citation numbers are assigned after hybrid retrieval ordering.
            Jumping opens the document viewer at the cited location.
          </p>
        </div>

        <div className="border-t border-border p-4">
          <Button
            type="button"
            className="w-full"
            onClick={() => onJump(citation)}
          >
            <ArrowUpRight className="h-4 w-4" />
            {citation.page
              ? `Jump to ${unit} ${citation.page}`
              : "Open source document"}
          </Button>
        </div>
      </aside>
    </div>
  );
}

function MetaCard({
  icon,
  label,
  value,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
}) {
  return (
    <div className="rounded-lg border border-border bg-card p-3">
      <p className="flex items-center gap-1.5 text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
        {icon}
        {label}
      </p>
      <p className="mt-1 text-sm font-semibold text-foreground">{value}</p>
    </div>
  );
}
