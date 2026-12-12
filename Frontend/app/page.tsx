"use client";

import * as React from "react";
import { useQueryClient } from "@tanstack/react-query";

import { ChatInterface } from "@/components/chat/ChatInterface";
import { CitationSidebar } from "@/components/chat/CitationSidebar";
import { DocumentPanel, type DocumentViewTarget } from "@/components/documents/DocumentPanel";
import { GroupList } from "@/components/groups/GroupList";
import { Header } from "@/components/layout/Header";
import {
  LeftSidebar,
  MobileNav,
  type AppView,
} from "@/components/layout/LeftSidebar";
import { OpsStatsModal } from "@/components/metrics/OpsStatsModal";
import { DocLinkManager } from "@/components/workspace/DocLinkManager";
import { WorkspaceList } from "@/components/workspace/WorkspaceList";
import { useDocuments, useWorkspaceDocuments } from "@/hooks/useDocuments";
import { useGroups, useWorkspaceGroupsWithDocuments } from "@/hooks/useGroups";
import { useWorkspaces, workspaceKeys } from "@/hooks/useWorkspaces";
import { documentKeys } from "@/hooks/useDocuments";
import type { Citation, DocumentGroup, Workspace } from "@/types/api";

export default function DashboardPage() {
  const workspaces = useWorkspaces();
  const documents = useDocuments();
  const [view, setView] = React.useState<AppView>("chat");
  const [activeWorkspaceId, setActiveWorkspaceId] = React.useState<string | null>(
    null,
  );
  const [managerWorkspace, setManagerWorkspace] =
    React.useState<Workspace | null>(null);
  const [viewerTarget, setViewerTarget] =
    React.useState<DocumentViewTarget | null>(null);
  const [citation, setCitation] = React.useState<Citation | null>(null);
  const [viewerGroup, setViewerGroup] =
    React.useState<DocumentGroup | null>(null);
  const [activeSessionId, setActiveSessionId] = React.useState<string | null>(
    null,
  );
  // Persist the last selected session so it reopens when returning to chat
  // from another panel (workspaces, documents, metrics).
  const lastSessionRef = React.useRef<string | null>(null);

  React.useEffect(() => {
    if (activeSessionId) {
      lastSessionRef.current = activeSessionId;
    }
  }, [activeSessionId]);

  React.useEffect(() => {
    if (view === "chat" && !activeSessionId && lastSessionRef.current) {
      setActiveSessionId(lastSessionRef.current);
    }
  }, [view, activeSessionId, lastSessionRef]);

  const activeWorkspace =
    workspaces.data?.find((workspace) => workspace.id === activeWorkspaceId) ??
    null;
  const workspaceDocuments = useWorkspaceDocuments(activeWorkspaceId);
  const groupsWithDocs = useWorkspaceGroupsWithDocuments(activeWorkspaceId);
  const groups = useGroups();

  const workspaceDocs = workspaceDocuments.data ?? [];
  const groupDocs = groupsWithDocs.data?.flatMap((group) => group.documents) ?? [];
  // Documents reachable for chat: directly linked workspace documents plus
  // documents reachable through doc groups linked to the workspace. De-dup by
  // id so a document linked both ways is counted once.
  const combinedDocuments = [
    ...new Map([...workspaceDocs, ...groupDocs].map((doc) => [doc.id, doc])).values(),
  ];
  const documentsLoading =
    workspaceDocuments.isLoading || groupsWithDocs.isLoading;

  React.useEffect(() => {
    if (!workspaces.data) return;
    setActiveWorkspaceId((current) => {
      if (current && workspaces.data.some((workspace) => workspace.id === current)) {
        return current;
      }
      return workspaces.data[0]?.id ?? null;
    });
  }, [workspaces.data]);

  React.useEffect(() => {
    if (view !== "documents") {
      setViewerTarget(null);
    }
  }, [view]);

  React.useEffect(() => {
    setActiveSessionId(null);
  }, [activeWorkspaceId]);

  // Refresh workspace data when the workspaces panel is opened instead of
  // polling continuously.
  const queryClient = useQueryClient();
  React.useEffect(() => {
    if (view !== "workspaces") return;
    queryClient.invalidateQueries({ queryKey: workspaceKeys.all });
    queryClient.invalidateQueries({
      queryKey: documentKeys.workspace(activeWorkspaceId ?? "none"),
    });
  }, [view, activeWorkspaceId, queryClient]);

  // Refresh documents when the documents panel is opened instead of relying on
  // continuous polling for non-active documents.
  React.useEffect(() => {
    if (view !== "documents") return;
    queryClient.invalidateQueries({ queryKey: documentKeys.all });
  }, [view, queryClient]);

  const jumpToCitation = (selected: Citation) => {
    setViewerTarget({
      documentId: selected.document_id,
      filename: selected.filename,
      page: selected.page ?? 1,
      nonce: Date.now(),
    });
    setCitation(null);
    setView("documents");
  };

  return (
    <div className="flex h-dvh overflow-hidden">
      <LeftSidebar
        view={view}
        onViewChange={setView}
        activeWorkspaceName={activeWorkspace?.name ?? null}
        activeWorkspaceId={activeWorkspaceId}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Header activeWorkspaceName={activeWorkspace?.name ?? null} />

        <main className="min-h-0 flex-1 overflow-hidden pb-14 md:pb-0">
          {view === "chat" ? (
            <ChatInterface
              workspace={activeWorkspace}
              documents={combinedDocuments}
              documentsLoading={documentsLoading}
              activeSessionId={activeSessionId}
              onActiveSessionChange={setActiveSessionId}
              onManageDocuments={() => {
                if (activeWorkspace) setManagerWorkspace(activeWorkspace);
              }}
              onGoToWorkspaces={() => setView("workspaces")}
              onOpenCitation={setCitation}
            />
          ) : (
            <div className="h-full overflow-y-auto p-4 md:p-6">
              <div className="mx-auto w-full max-w-7xl">
                {view === "workspaces" ? (
                  <WorkspaceList
                    activeWorkspaceId={activeWorkspaceId}
                    onSelect={setActiveWorkspaceId}
                    onManageDocuments={setManagerWorkspace}
                  />
                ) : null}

                {view === "documents" ? (
                  <>
                    <DocumentPanel
                      documents={documents.data ?? []}
                      isLoading={documents.isLoading}
                      target={viewerTarget}
                      onClose={() => setViewerTarget(null)}
                    />
                    <GroupList
                      groups={groups.data ?? []}
                      isLoading={groups.isLoading}
                      onGroupSelect={(group) => {
                        setViewerGroup(group);
                        setView("documents");
                      }}
                    />
                  </>
                ) : null}

                {view === "metrics" ? <OpsStatsModal /> : null}
              </div>
            </div>
          )}
        </main>
      </div>

      <MobileNav view={view} onViewChange={setView} />

      <CitationSidebar
        citation={citation}
        onClose={() => setCitation(null)}
        onJump={jumpToCitation}
      />

      {managerWorkspace ? (
        <DocLinkManager
          workspace={managerWorkspace}
          open
          onOpenChange={(open) => {
            if (!open) setManagerWorkspace(null);
          }}
        />
      ) : null}
    </div>
  );
}
