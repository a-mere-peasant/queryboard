"use client";

import * as React from "react";
import {
  FolderKanban,
  Loader2,
  Minus,
  Plus,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import {
  useAddDocumentToGroup,
  useCreateGroup,
  useGroupDocuments,
  useGroupWorkspaces,
  useGroups,
  useLinkGroupToWorkspace,
  useRemoveDocumentFromGroup,
  useUnlinkGroupFromWorkspace,
} from "@/hooks/useGroups";
import { useDocuments } from "@/hooks/useDocuments";
import { useWorkspaces } from "@/hooks/useWorkspaces";
import { cn, formatDate } from "@/lib/utils";
import type { DocumentGroup, DocumentRead } from "@/types/api";

interface GroupListProps {
  groups: DocumentGroup[];
  isLoading: boolean;
  onGroupSelect: (group: DocumentGroup) => void;
}

export function GroupList({
  groups,
  isLoading,
  onGroupSelect,
}: GroupListProps) {
  const createGroup = useCreateGroup();
  const [name, setName] = React.useState("");
  const [openGroupId, setOpenGroupId] = React.useState<string | null>(null);

  const handleCreate = (event: React.FormEvent) => {
    event.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) return;
    createGroup.mutate({ name: trimmed }, {
      onSuccess: () => {
        setName("");
      },
    });
  };

  if (isLoading) {
    return (
      <div className="space-y-2">
        {[0, 1, 2].map((item) => (
          <Skeleton key={item} className="h-20 w-full rounded-xl" />
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <form
        onSubmit={handleCreate}
        className="flex flex-col gap-2 rounded-xl border border-border bg-card p-4 sm:flex-row sm:items-center"
      >
        <div className="flex-1">
          <Input
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="New group name"
            maxLength={255}
            disabled={createGroup.isPending}
          />
        </div>
        <Button type="submit" disabled={createGroup.isPending}>
          {createGroup.isPending ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Plus className="h-4 w-4" />
          )}
          Create group
        </Button>
      </form>

      {groups.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border bg-card/40 px-6 py-14 text-center">
          <FolderKanban className="mx-auto h-8 w-8 text-muted-foreground" />
          <p className="mt-3 text-sm font-medium">No groups yet</p>
          <p className="mt-1 text-xs text-muted-foreground">
            Create a group to organize documents across workspaces.
          </p>
        </div>
      ) : (
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
          {groups.map((group) => (
            <div
              key={group.id}
              className="rounded-xl border bg-card p-4 hover:border-border/80 transition-colors cursor-pointer"
              onClick={() => onGroupSelect(group)}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-foreground">
                    {group.name}
                  </p>
                  <p className="text-[11px] text-muted-foreground">
                    Created {formatDate(group.created_at)}
                  </p>
                </div>
                <div className="flex items-center gap-1">
                  <Button
                    type="button"
                    variant="outline"
                    size="icon"
                    onClick={(event) => {
                      event.stopPropagation();
                      setOpenGroupId(group.id);
                    }}
                    title="Open group details"
                  >
                    <FolderKanban className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {openGroupId && (
        <GroupDetailDialog
          groupId={openGroupId}
          onClose={() => setOpenGroupId(null)}
        />
      )}
    </div>
  );
}

interface GroupDetailDialogProps {
  groupId: string;
  onClose: () => void;
}

function GroupDetailDialog({ groupId, onClose }: GroupDetailDialogProps) {
  const { data: groups } = useGroups();
  const { data: allDocuments } = useDocuments();
  const { data: workspaces } = useWorkspaces();
  const group = groups?.find((g) => g.id === groupId);
  const {
    data: groupDocuments = [],
    isLoading: groupDocumentsLoading,
  } = useGroupDocuments(groupId);
  const addDocToGroup = useAddDocumentToGroup();
  const removeDocFromGroup = useRemoveDocumentFromGroup();
  const linkGroup = useLinkGroupToWorkspace();
  const unlinkGroup = useUnlinkGroupFromWorkspace();
  const { data: linkedWorkspaceIds = [] } = useGroupWorkspaces(groupId);
  const { toast } = useToast();

  const [docFilter, setDocFilter] = React.useState("");
  const [linking, setLinking] = React.useState<Set<string>>(new Set());

  if (!group) return null;

  const groupDocIds = new Set(groupDocuments.map((doc) => doc.id));
  const allDocs = (allDocuments ?? [])
    .filter((doc) => doc.status === "ready")
    .filter((doc) => !groupDocIds.has(doc.id))
    .filter((doc) =>
      doc.filename.toLowerCase().includes(docFilter.toLowerCase())
    );

  const isLinkedTo = (workspaceId: string) => linkedWorkspaceIds.includes(workspaceId);

  const handleAddDocument = (documentId: string, filename: string) => {
    addDocToGroup.mutate(
      { groupId, documentId },
      {
        onSuccess: () => {
          toast({
            title: "Document added",
            description: `${filename} added to group.`,
            variant: "default",
          });
        },
      }
    );
  };

  const handleRemoveDocument = (documentId: string, filename: string) => {
    removeDocFromGroup.mutate(
      { groupId, documentId },
      {
        onSuccess: () => {
          toast({
            title: "Document removed",
            description: `${filename} removed from group.`,
            variant: "default",
          });
        },
      }
    );
  };

  const toggleLink = async (workspaceId: string) => {
    setLinking((prev) => new Set(prev).add(workspaceId));
    try {
      if (isLinkedTo(workspaceId)) {
        await unlinkGroup.mutateAsync({
          groupId,
          workspaceId,
        });
        toast({
          title: "Group unlinked",
          description: `Unlinked from workspace.`,
          variant: "default",
        });
      } else {
        await linkGroup.mutateAsync({
          groupId,
          workspaceId,
        });
        toast({
          title: "Group linked",
          description: `Linked to workspace.`,
          variant: "default",
        });
      }
    } catch {
      // Error handled by react-query
    } finally {
      setLinking((prev) => {
        const next = new Set(prev);
        next.delete(workspaceId);
        return next;
      });
    }
  };

  return (
    <Dialog open onOpenChange={onClose}>
      <DialogContent className="sm:max-w-[600px] p-0">
        <DialogHeader>
          <DialogTitle>{group.name}</DialogTitle>
          <DialogDescription>
            Manage documents and workspace links for this group.
          </DialogDescription>
        </DialogHeader>

        <div className="p-4 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-foreground">
              Documents in group
            </h3>
          </div>

          <div className="max-h-64 overflow-y-auto space-y-1">
            {groupDocumentsLoading ? (
              [0, 1, 2].map((item) => (
                <Skeleton key={item} className="h-10 rounded-lg" />
              ))
            ) : groupDocuments.length === 0 ? (
              <div className="px-2 py-2 text-xs text-muted-foreground text-center">
                No documents in this group yet.
              </div>
            ) : (
              groupDocuments.map((doc) => (
                <div
                  key={doc.id}
                  className="flex items-center justify-between px-2 py-1.5 rounded-lg hover:bg-secondary/50 cursor-pointer"
                >
                  <div className="flex items-center gap-2 truncate">
                    <span className="text-[11px] text-muted-foreground truncate">
                      {doc.filename}
                    </span>
                  </div>
                  <Button
                    type="button"
                    variant="destructive"
                    size="icon"
                    disabled={removeDocFromGroup.isPending}
                    onClick={(event) => {
                      event.stopPropagation();
                      handleRemoveDocument(doc.id, doc.filename);
                    }}
                    title="Remove from group"
                  >
                    <Minus className="h-3 w-3" />
                  </Button>
                </div>
              ))
            )}
          </div>

          <div className="mt-4 pt-4 border-t space-y-2">
            <div className="flex items-center justify-between">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                Add documents from repository
              </h4>
            </div>
            <Input
              placeholder="Filter documents…"
              value={docFilter}
              onChange={(event) => setDocFilter(event.target.value)}
              className="mb-2"
            />
            <div className="max-h-64 overflow-y-auto space-y-1">
              {allDocuments === undefined ? (
                [0, 1, 2].map((item) => (
                  <Skeleton key={item} className="h-10 rounded-lg" />
                ))
              ) : allDocs.length === 0 ? (
                <div className="px-2 py-2 text-xs text-muted-foreground text-center">
                  No documents available to add.
                </div>
              ) : (
                allDocs.map((doc) => (
                  <div
                    key={doc.id}
                    className="flex items-center justify-between px-2 py-1.5 rounded-lg hover:bg-secondary/50 cursor-pointer"
                  >
                    <div className="flex items-center gap-2 truncate">
                      <span className="text-[11px] text-muted-foreground truncate">
                        {doc.filename}
                      </span>
                    </div>
                    <Button
                      type="button"
                      variant="outline"
                      size="icon"
                      disabled={addDocToGroup.isPending}
                      onClick={(event) => {
                        event.stopPropagation();
                        handleAddDocument(doc.id, doc.filename);
                      }}
                      title="Add to group"
                    >
                      <Plus className="h-3 w-3" />
                    </Button>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="mt-4 pt-4 border-t">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              Workspace links
            </h4>
            <div className="mt-2 space-y-1">
              {workspaces?.map((ws) => (
                <div
                  key={ws.id}
                  className="flex items-center justify-between px-2 py-1.5 rounded-lg hover:bg-secondary/50"
                >
                  <span className="text-[11px] text-muted-foreground truncate">
                    {ws.name}
                  </span>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    disabled={linking.has(ws.id)}
                    onClick={(event) => {
                      event.stopPropagation();
                      toggleLink(ws.id);
                    }}
                    title={
                      isLinkedTo(ws.id)
                        ? "Unlink from workspace"
                        : "Link to workspace"
                    }
                  >
                    {linking.has(ws.id) ? (
                      <Loader2 className="h-3 w-3 animate-spin" />
                    ) : isLinkedTo(ws.id) ? (
                      <Minus className="h-3 w-3" />
                    ) : (
                      <Plus className="h-3 w-3" />
                    )}
                  </Button>
                </div>
              ))}
            </div>
          </div>
        </div>

        <DialogFooter>
          <Button type="button" variant="outline" onClick={onClose}>
            Close
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
