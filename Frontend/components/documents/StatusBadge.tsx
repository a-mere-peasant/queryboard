import { Badge } from "@/components/ui/badge";
import type { DocumentStatus } from "@/types/api";

const statusConfig: Record<
  DocumentStatus,
  { label: string; variant: "info" | "warning" | "success" | "destructive" }
> = {
  uploaded: { label: "Uploaded", variant: "info" },
  processing: { label: "Processing", variant: "warning" },
  ready: { label: "Ready", variant: "success" },
  failed: { label: "Failed", variant: "destructive" },
};

export function StatusBadge({ status }: { status: DocumentStatus }) {
  const config = statusConfig[status];
  return (
    <Badge variant={config.variant}>
      <span
        className={
          status === "processing"
            ? "h-1.5 w-1.5 animate-pulse rounded-full bg-current"
            : "h-1.5 w-1.5 rounded-full bg-current"
        }
      />
      {config.label}
    </Badge>
  );
}
