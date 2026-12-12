"use client";

import * as React from "react";
import {
  Activity,
  Database,
  FileText,
  FolderKanban,
  MessageSquare,
} from "lucide-react";

import { cn } from "@/lib/utils";

export type AppView = "chat" | "workspaces" | "documents" | "metrics";

const navItems: {
  id: AppView;
  label: string;
  shortLabel: string;
  icon: typeof MessageSquare;
}[] = [
  { id: "chat", label: "Chat", shortLabel: "Chat", icon: MessageSquare },
  {
    id: "workspaces",
    label: "Workspaces",
    shortLabel: "Spaces",
    icon: FolderKanban,
  },
  { id: "documents", label: "Documents", shortLabel: "Docs", icon: FileText },
  {
    id: "metrics",
    label: "Processing Status and Metrics",
    shortLabel: "Metrics",
    icon: Activity,
  },
];

interface LeftSidebarProps {
  view: AppView;
  onViewChange: (view: AppView) => void;
  activeWorkspaceName: string | null;
  activeWorkspaceId: string | null;
}

export function LeftSidebar({
  view,
  onViewChange,
  activeWorkspaceName,
  activeWorkspaceId,
}: LeftSidebarProps) {
  return (
    <aside className="hidden w-64 shrink-0 flex-col border-r border-border bg-[#0b0b0d] md:flex">
      <div className="flex h-16 items-center gap-3 border-b border-border px-5">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-lg shadow-primary/20">
          <Database className="h-4 w-4" />
        </div>
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold tracking-tight">
            QueryBoard
          </p>
          <p className="truncate text-[11px] text-muted-foreground">
            Document intelligence
          </p>
        </div>
      </div>

      <nav className="flex flex-1 flex-col gap-1 p-3">
        {navItems.slice(0, 3).map((item) => (
          <SidebarItem
            key={item.id}
            item={item}
            active={view === item.id}
            onClick={() => onViewChange(item.id)}
          />
        ))}

        <div className="mt-auto space-y-3 pt-4">
          <div className="rounded-lg border border-border bg-secondary/40 p-3">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
              Active workspace
            </p>
            <div className="mt-1 flex items-center gap-2">
              <p className="truncate text-sm font-medium text-foreground">
                {activeWorkspaceName ?? "None selected"}
              </p>
            </div>
          </div>
          {navItems.slice(3).map((item) => (
            <SidebarItem
              key={item.id}
              item={item}
              active={view === item.id}
              onClick={() => onViewChange(item.id)}
            />
          ))}
        </div>
      </nav>
    </aside>
  );
}

function SidebarItem({
  item,
  active,
  onClick,
}: {
  item: (typeof navItems)[number];
  active: boolean;
  onClick: () => void;
}) {
  const Icon = item.icon;
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        "group flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm font-medium transition-colors",
        active
          ? "bg-primary/15 text-primary"
          : "text-muted-foreground hover:bg-secondary hover:text-foreground",
      )}
    >
      <Icon
        className={cn(
          "h-4 w-4 shrink-0",
          active ? "text-primary" : "text-muted-foreground group-hover:text-foreground",
        )}
      />
      <span className="line-clamp-2">{item.label}</span>
    </button>
  );
}

export function MobileNav({
  view,
  onViewChange,
}: {
  view: AppView;
  onViewChange: (view: AppView) => void;
}) {
  return (
    <nav className="fixed inset-x-0 bottom-0 z-40 flex border-t border-border bg-[#0b0b0d]/95 backdrop-blur md:hidden">
      {navItems.map((item) => {
        const Icon = item.icon;
        const active = view === item.id;
        return (
          <button
            key={item.id}
            type="button"
            onClick={() => onViewChange(item.id)}
            className={cn(
              "flex flex-1 flex-col items-center gap-1 px-1 py-2.5 text-[10px] font-medium",
              active ? "text-primary" : "text-muted-foreground",
            )}
          >
            <Icon className="h-4 w-4" />
            {item.shortLabel}
          </button>
        );
      })}
    </nav>
  );
}
