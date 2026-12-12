"use client";

import * as React from "react";
import { FileUp, Loader2, UploadCloud } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useToast } from "@/components/ui/toast";
import { useUploadDocument } from "@/hooks/useDocuments";
import { ApiError } from "@/lib/api-client";
import {
  DOCUMENT_ACCEPT,
  DOCUMENT_SUPPORT_LABEL,
  documentKind,
} from "@/lib/documents";
import { MAX_UPLOAD_MB, cn } from "@/lib/utils";

export function Uploader() {
  const upload = useUploadDocument();
  const { toast } = useToast();
  const inputRef = React.useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const handleFile = (file: File | undefined) => {
    setError(null);
    if (!file) return;
    if (!documentKind(file.type, file.name)) {
      setError(`Only ${DOCUMENT_SUPPORT_LABEL} files are accepted.`);
      return;
    }
    if (file.size > MAX_UPLOAD_MB * 1024 * 1024) {
      setError(`The file exceeds the ${MAX_UPLOAD_MB} MB upload limit.`);
      return;
    }
    upload.mutate(file, {
      onSuccess: (document) => {
        toast({
          title: "Upload received",
          description: `${document.filename} is queued for ingestion.`,
          variant: "success",
        });
        if (inputRef.current) inputRef.current.value = "";
      },
      onError: (mutationError) => {
        const message =
          mutationError instanceof ApiError
            ? mutationError.message
            : "The upload could not be completed.";
        setError(message);
      },
    });
  };

  return (
    <div className="space-y-2">
      <div
        role="button"
        tabIndex={0}
        onClick={() => inputRef.current?.click()}
        onKeyDown={(event) => {
          if (event.key === "Enter" || event.key === " ") {
            inputRef.current?.click();
          }
        }}
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          handleFile(event.dataTransfer.files[0]);
        }}
        className={cn(
          "flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-border bg-card/50 px-6 py-8 text-center transition-colors",
          dragging && "border-primary bg-primary/5",
          upload.isPending && "pointer-events-none opacity-70",
        )}
      >
        <div className="flex h-11 w-11 items-center justify-center rounded-full bg-primary/10 text-primary">
          {upload.isPending ? (
            <Loader2 className="h-5 w-5 animate-spin" />
          ) : (
            <UploadCloud className="h-5 w-5" />
          )}
        </div>
        <div>
          <p className="text-sm font-medium text-foreground">
            {upload.isPending
              ? "Uploading document…"
              : "Drop a document here or click to browse"}
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            {DOCUMENT_SUPPORT_LABEL} · up to {MAX_UPLOAD_MB} MB · duplicate files
            are deduplicated
          </p>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={upload.isPending}
          onClick={(event) => {
            event.stopPropagation();
            inputRef.current?.click();
          }}
        >
          <FileUp className="h-3.5 w-3.5" />
          Choose file
        </Button>
        <input
          ref={inputRef}
          type="file"
          accept={DOCUMENT_ACCEPT}
          className="hidden"
          onChange={(event) => handleFile(event.target.files?.[0])}
        />
      </div>
      {error ? (
        <p className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-300">
          {error}
        </p>
      ) : null}
    </div>
  );
}
