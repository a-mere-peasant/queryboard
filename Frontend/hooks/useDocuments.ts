"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiPage, apiRequest } from "@/lib/api-client";
import { normalizeDocumentFile } from "@/lib/documents";
import { isActiveStatus } from "@/lib/utils";
import type { DocumentRead } from "@/types/api";

export const documentKeys = {
  all: ["documents"] as const,
  workspace: (workspaceId: string) =>
    ["workspace-documents", workspaceId] as const,
};

export function useDocuments() {
  return useQuery({
    queryKey: documentKeys.all,
    queryFn: async () => {
      const page = await apiPage<DocumentRead>("/v1/documents", { limit: 200 });
      return page.items;
    },
    refetchInterval: (query) => {
      const documents = query.state.data;
      return documents?.some((document) => isActiveStatus(document.status))
        ? 2000
        : false;
    },
  });
}

export function useWorkspaceDocuments(workspaceId: string | null) {
  return useQuery({
    queryKey: documentKeys.workspace(workspaceId ?? "none"),
    queryFn: async () => {
      const page = await apiPage<DocumentRead>(
        `/v1/workspaces/${workspaceId}/documents`,
        { limit: 200 },
      );
      return page.items;
    },
    enabled: Boolean(workspaceId),
    refetchInterval: (query) => {
      const documents = query.state.data;
      return documents?.some((document) => isActiveStatus(document.status))
        ? 2000
        : false;
    },
  });
}

export function useUploadDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => {
      const formData = new FormData();
      formData.append("file", normalizeDocumentFile(file));
      return apiRequest<DocumentRead>("/v1/documents", {
        method: "POST",
        body: formData,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: documentKeys.all });
      queryClient.invalidateQueries({ queryKey: ["workspace-documents"] });
    },
  });
}

export function useReprocessDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (documentId: string) =>
      apiRequest<DocumentRead>(`/v1/documents/${documentId}/reprocess`, {
        method: "POST",
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: documentKeys.all });
      queryClient.invalidateQueries({ queryKey: ["workspace-documents"] });
    },
  });
}

export function useDeleteDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (documentId: string) =>
      apiRequest<void>(`/v1/documents/${documentId}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: documentKeys.all });
      queryClient.invalidateQueries({ queryKey: ["workspace-documents"] });
    },
  });
}

export function useGenerateDocumentSummary() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (documentId: string) =>
      apiRequest<DocumentRead>(
        `/v1/documents/${documentId}/summarize`,
        { method: "POST" },
      ),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: documentKeys.all });
      queryClient.invalidateQueries({ queryKey: ["workspace-documents"] });
    },
  });
}
