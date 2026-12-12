"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiPage, apiRequest } from "@/lib/api-client";
import type { DocumentRead, Workspace } from "@/types/api";

export const workspaceKeys = {
  all: ["workspaces"] as const,
};

export function useWorkspaces() {
  return useQuery({
    queryKey: workspaceKeys.all,
    queryFn: async () => {
      const page = await apiPage<Workspace>("/v1/workspaces", { limit: 200 });
      return page.items;
    },
  });
}

export function useCreateWorkspace() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (name: string) =>
      apiRequest<Workspace>("/v1/workspaces", {
        method: "POST",
        json: { name },
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: workspaceKeys.all });
    },
  });
}

export function useAddDocumentToWorkspace(workspaceId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (documentId: string) =>
      apiRequest<DocumentRead>(`/v1/workspaces/${workspaceId}/documents`, {
        method: "POST",
        json: { document_id: documentId },
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ["workspace-documents", workspaceId],
      });
    },
  });
}

export function useRemoveDocumentFromWorkspace(workspaceId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (documentId: string) =>
      apiRequest<void>(
        `/v1/workspaces/${workspaceId}/documents/${documentId}`,
        { method: "DELETE" },
      ),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ["workspace-documents", workspaceId],
      });
    },
  });
}
