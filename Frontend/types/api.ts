export type DocumentStatus = "uploaded" | "processing" | "ready" | "failed";

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface DocumentRead {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  sha256: string;
  storage_backend: string;
  status: DocumentStatus;
  error: string | null;
  page_count: number | null;
  chunk_count: number | null;
  created_at: string;
  updated_at: string;
  processed_at: string | null;
  summary: string | null;
}

export interface Workspace {
  id: string;
  name: string;
  created_at: string;
}

export interface Citation {
  number: number;
  chunk_id: string;
  document_id: string;
  filename: string;
  page: number | null;
  snippet: string;
}

export type ChatRole = "user" | "assistant";

export interface ChatMessage {
  id: string;
  session_id?: string;
  role: ChatRole;
  content: string;
  sources: Citation[] | null;
  created_at: string;
  isOptimistic?: boolean;
}

export interface ChatSession {
  id: string;
  workspace_id: string;
  title: string | null;
  created_at: string;
}

export interface ChatAnswer {
  user_message: ChatMessage;
  assistant_message: ChatMessage;
  citations: Citation[];
  follow_ups?: string[];
}

export interface ChatMessageSend {
  content: string;
  model?: string;
}

export interface DocumentStatusCounts {
  uploaded: number;
  processing: number;
  ready: number;
  failed: number;
}

export interface OpsStats {
  documents: {
    total: number;
    by_status: DocumentStatusCounts;
    total_pages: number;
    total_chunks: number;
  };
  processing_metrics: {
    active_jobs: number;
    all_time_processed: number;
    all_time_failed: number;
    failure_rate: number;
  };
}

export interface ReadyCheck {
  status: string;
  latency_ms: number | null;
  detail: string | null;
}

export interface ReadyResponse {
  status: string;
  checks: Record<string, ReadyCheck>;
}

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details: { field: string; message: string }[] | null;
  };
  request_id: string | null;
}

export interface DocumentGroup {
  id: string;
  name: string;
  created_at: string;
}

export interface DocumentGroupCreate {
  name: string;
}

export interface DocumentGroupAdd {
  document_id: string;
}

export interface DocumentGroupWithDocuments {
  id: string;
  name: string;
  created_at: string;
  documents: DocumentRead[];
}

export interface GroupWorkspaceLink {
  group_id: string;
  workspace_id: string;
}
