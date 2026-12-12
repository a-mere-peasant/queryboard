"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiRequest } from "@/lib/api-client";
import type {
  DocumentGroup,
  DocumentGroupAdd,
  DocumentGroupCreate,
  DocumentGroupWithDocuments,
  DocumentRead,
  Page,
} from "@/types/api";

const groupsKey = ["document-groups"] as const;
const groupDocumentsKey = (groupId: string) =>
  ["document-groups", groupId, "documents"] as const;
const workspaceGroupsKey = (workspaceId: string) =>
  ["document-groups", "workspace", workspaceId] as const;
const workspaceGroupsWithDocsKey = (workspaceId: string) =>
  ["document-groups", "workspace", workspaceId, "with-documents"] as const;
const groupLinkedKey = (groupId: string, workspaceId: string) =>
  ["document-groups", groupId, "workspace", workspaceId, "linked"] as const;
const groupWorkspacesKey = (groupId: string) =>
  ["document-groups", groupId, "workspaces"] as const;

export function useGroups() {
  return useQuery({
    queryKey: groupsKey,
    queryFn: async () => {
      const response = await apiRequest<Page<DocumentGroup>>("/v1/groups");
      return response.items;
    },
  });
}

export function useGroup(groupId: string | null) {
  return useQuery({
    queryKey: [...groupsKey, groupId] as const,
    queryFn: async () => {
      if (!groupId) return null;
      const response = await apiRequest<DocumentGroup>(
        `/v1/groups/${groupId}`
      );
      return response;
    },
    enabled: Boolean(groupId),
  });
}

export function useWorkspaceGroups(workspaceId: string | null) {
  return useQuery({
    queryKey: workspaceGroupsKey(workspaceId ?? "none"),
    queryFn: async () => {
      if (!workspaceId) return [];
      const response = await apiRequest<Page<DocumentGroup>>(
        `/v1/groups/workspace/${workspaceId}`
      );
      return response.items;
    },
    enabled: Boolean(workspaceId),
  });
}

export function useWorkspaceGroupsWithDocuments(
  workspaceId: string | null
) {
  return useQuery({
    queryKey: workspaceGroupsWithDocsKey(workspaceId ?? "none"),
    queryFn: async () => {
      if (!workspaceId) return [];
      const response = await apiRequest<DocumentGroupWithDocuments[]>(
        `/v1/groups/workspace/${workspaceId}/with-documents`
      );
      return response;
    },
    enabled: Boolean(workspaceId),
  });
}

export function useGroupDocuments(groupId: string | null) {
  return useQuery({
    queryKey: groupDocumentsKey(groupId ?? "none"),
    queryFn: async () => {
      if (!groupId) return [];
      const response = await apiRequest<DocumentRead[]>(
        `/v1/groups/${groupId}/documents`
      );
      return response;
    },
    enabled: Boolean(groupId),
  });
}

export function useIsGroupLinked(
  groupId: string | null,
  workspaceId: string | null
) {
  return useQuery({
    queryKey: groupLinkedKey(groupId ?? "", workspaceId ?? ""),
    queryFn: async () => {
      if (!groupId || !workspaceId) return false;
      const response = await apiRequest<boolean>(
        `/v1/groups/${groupId}/workspace/${workspaceId}/linked`
      );
      return response;
    },
    enabled: Boolean(groupId && workspaceId),
  });
}

export function useGroupWorkspaces(groupId: string | null) {
  return useQuery({
    queryKey: groupWorkspacesKey(groupId ?? ""),
    queryFn: async () => {
      if (!groupId) return [];
      const response = await apiRequest<string[]>(
        `/v1/groups/${groupId}/workspaces`
      );
      return response;
    },
    enabled: Boolean(groupId),
  });
}

export function useCreateGroup() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: DocumentGroupCreate) =>
      apiRequest<DocumentGroup>("/v1/groups", {
        method: "POST",
        json: payload,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: groupsKey });
    },
  });
}

export function useAddDocumentToGroup() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ groupId, documentId }: { groupId: string; documentId: string }) =>
      apiRequest<DocumentGroup>(`/v1/groups/${groupId}/documents`, {
        method: "POST",
        json: { document_id: documentId },
      }),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: groupsKey });
      queryClient.invalidateQueries({
        queryKey: groupDocumentsKey(variables.groupId),
      });
    },
  });
}

export function useRemoveDocumentFromGroup() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ groupId, documentId }: { groupId: string; documentId: string }) =>
      apiRequest<void>(`/v1/groups/${groupId}/documents/${documentId}`, {
        method: "DELETE",
      }),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: groupsKey });
      queryClient.invalidateQueries({
        queryKey: groupDocumentsKey(variables.groupId),
      });
    },
  });
}

export function useLinkGroupToWorkspace() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ groupId, workspaceId }: { groupId: string; workspaceId: string }) =>
      apiRequest<void>(
        `/v1/groups/${groupId}/workspace/${workspaceId}`,
        { method: "POST" }
      ),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: groupsKey });
      queryClient.invalidateQueries({
        queryKey: workspaceGroupsKey(variables.workspaceId),
      });
      queryClient.invalidateQueries({
        queryKey: workspaceGroupsWithDocsKey(variables.workspaceId),
      });
      queryClient.invalidateQueries({
        queryKey: groupLinkedKey(
          variables.groupId,
          variables.workspaceId
        ),
      });
      queryClient.invalidateQueries({
        queryKey: groupWorkspacesKey(variables.groupId),
      });
    },
  });
}

export function useUnlinkGroupFromWorkspace() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ groupId, workspaceId }: { groupId: string; workspaceId: string }) =>
      apiRequest<void>(
        `/v1/groups/${groupId}/workspace/${workspaceId}`,
        { method: "DELETE" }
      ),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: groupsKey });
      queryClient.invalidateQueries({
        queryKey: workspaceGroupsKey(variables.workspaceId),
      });
      queryClient.invalidateQueries({
        queryKey: workspaceGroupsWithDocsKey(variables.workspaceId),
      });
      queryClient.invalidateQueries({
        queryKey: groupLinkedKey(
          variables.groupId,
          variables.workspaceId
        ),
      });
      queryClient.invalidateQueries({
        queryKey: groupWorkspacesKey(variables.groupId),
      });
    },
  });
}
