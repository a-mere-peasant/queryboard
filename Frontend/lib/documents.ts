export const DOCUMENT_CONTENT_TYPES = {
  pdf: "application/pdf",
  docx: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  pptx: "application/vnd.openxmlformats-officedocument.presentationml.presentation",
} as const;

export type DocumentKind = keyof typeof DOCUMENT_CONTENT_TYPES;

const EXTENSION_KINDS: Record<string, DocumentKind> = {
  pdf: "pdf",
  docx: "docx",
  pptx: "pptx",
};

export const DOCUMENT_SUPPORT_LABEL = "PDF, DOCX, and PPTX";

export const DOCUMENT_ACCEPT = [
  ...Object.values(DOCUMENT_CONTENT_TYPES),
  ...Object.keys(EXTENSION_KINDS).map((extension) => `.${extension}`),
].join(",");

export function documentKindFromFilename(
  filename: string | null | undefined,
): DocumentKind | null {
  const extension = filename?.toLowerCase().match(/\.([a-z0-9]+)$/)?.[1];
  return extension ? (EXTENSION_KINDS[extension] ?? null) : null;
}

export function documentKind(
  contentType?: string | null,
  filename?: string | null,
): DocumentKind | null {
  const normalized = (contentType ?? "").split(";", 1)[0].trim().toLowerCase();
  const match = (
    Object.entries(DOCUMENT_CONTENT_TYPES) as [DocumentKind, string][]
  ).find(([, value]) => value === normalized);
  return match?.[0] ?? documentKindFromFilename(filename);
}

export function documentKindLabel(kind: DocumentKind | null): string {
  return kind ? kind.toUpperCase() : "Document";
}

export function documentLocationUnit(kind: DocumentKind | null): "page" | "slide" {
  return kind === "pptx" ? "slide" : "page";
}

export function documentLocationLabel(
  kind: DocumentKind | null,
  page: number | null | undefined,
): string {
  if (!page) return "Location unavailable";
  const unit = documentLocationUnit(kind);
  return `${unit === "slide" ? "Slide" : "Page"} ${page}`;
}

export function formatDocumentCount(
  kind: DocumentKind | null,
  count: number | null | undefined,
): string {
  if (count === null || count === undefined) return "—";
  const unit = documentLocationUnit(kind);
  return `${count} ${unit}${count === 1 ? "" : "s"}`;
}

export function supportsInlinePreview(kind: DocumentKind | null): boolean {
  return kind === "pdf";
}

export function normalizeDocumentFile(file: File): File {
  const kind = documentKindFromFilename(file.name) ?? documentKind(file.type);
  if (!kind) return file;
  const contentType = DOCUMENT_CONTENT_TYPES[kind];
  if (file.type === contentType) return file;
  return new File([file], file.name, { type: contentType });
}
