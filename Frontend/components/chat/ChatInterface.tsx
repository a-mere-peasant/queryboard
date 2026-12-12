"use client";

import * as React from "react";
import {
	AlertTriangle,
	ArrowUp,
	Bot,
	Loader2,
	MessageSquare,
	Plus,
	RefreshCw,
	Sparkles,
} from "lucide-react";

import { MessageItem } from "@/components/chat/MessageItem";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import {
	useChatMessages,
	useChatSessions,
	useCreateChatSession,
	useSendMessage,
} from "@/hooks/useChat";
import { ApiError } from "@/lib/api-client";
import { apiRequest } from "@/lib/api-client";
import { cn, formatRelative } from "@/lib/utils";
import type { Citation, DocumentRead, Workspace } from "@/types/api";

interface ChatInterfaceProps {
	workspace: Workspace | null;
	documents: DocumentRead[];
	documentsLoading: boolean;
	activeSessionId: string | null;
	onActiveSessionChange: (sessionId: string | null) => void;
	onManageDocuments: () => void;
	onGoToWorkspaces: () => void;
	onOpenCitation: (citation: Citation) => void;
}

interface PendingMessage {
	content: string;
	tempId: string;
	status: "loading" | "error";
	error?: string;
}

export function ChatInterface({
	workspace,
	documents,
	documentsLoading,
	activeSessionId,
	onActiveSessionChange,
	onManageDocuments,
	onGoToWorkspaces,
	onOpenCitation,
}: ChatInterfaceProps) {
	const workspaceId = workspace?.id ?? null;
	const sessions = useChatSessions(workspaceId);
	const createSession = useCreateChatSession(workspaceId ?? "");
	const messages = useChatMessages(activeSessionId);
	const sendMessage = useSendMessage(activeSessionId ?? "no-session");
	const [input, setInput] = React.useState("");
	const [pending, setPending] = React.useState<PendingMessage | null>(null);
	const [sessionCost, setSessionCost] = React.useState<number | null>(null);
	const [selectedModel, setSelectedModel] = React.useState<string>("gpt-5");
	const bottomRef = React.useRef<HTMLDivElement>(null);

	const readyDocuments = documents.filter(
		(document) => document.status === "ready",
	);
	const activeDocuments = documents.filter(
		(document) =>
			document.status === "processing" || document.status === "uploaded",
	);
	const activeSession =
		sessions.data?.find((session) => session.id === activeSessionId) ?? null;
	const chatMessages = messages.data ?? [];

	React.useEffect(() => {
		onActiveSessionChange(null);
		setPending(null);
		setInput("");
	}, [workspaceId, onActiveSessionChange]);

	React.useEffect(() => {
		bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
	}, [chatMessages.length, pending?.status, activeSessionId]);

	React.useEffect(() => {
		if (!activeSessionId) {
			setSessionCost(null);
			return;
		}
		let cancelled = false;
		apiRequest<{ cost_usd: number }>(
			`/v1/usage/session/${activeSessionId}`,
		).then((data) => {
			if (!cancelled) setSessionCost(data.cost_usd ?? 0);
		});
		return () => {
			cancelled = true;
		};
	}, [activeSessionId]);

	const startSession = () => {
		createSession.mutate(undefined, {
			onSuccess: (session) => {
				onActiveSessionChange(session.id);
			},
		});
	};

	const runSend = (content: string) => {
		if (!activeSessionId) return;
		const tempId = crypto.randomUUID();
		setPending({ content, tempId, status: "loading" });
		setInput("");
		sendMessage.mutate(
			{ content, tempId, model: selectedModel },
			{
				onSuccess: (_result) => {
					setPending(null);
					if (activeSessionId) {
						apiRequest<{ cost_usd: number }>(
							`/v1/usage/session/${activeSessionId}`,
						).then((data) => {
							setSessionCost(data.cost_usd ?? 0);
						});
					}
				},
				onError: (error) => {
					setPending({
						content,
						tempId,
						status: "error",
						error: describeChatError(error),
					});
					setInput(content);
				},
			},
		);
	};

	const submit = () => {
		const content = input.trim();
		if (!content || !activeSessionId || pending?.status === "loading") return;
		if (readyDocuments.length === 0) return;
		runSend(content);
	};

	const retry = () => {
		if (!pending || pending.status !== "error") return;
		runSend(pending.content);
	};

	if (!workspace) {
		return (
			<CenteredState
				icon={<MessageSquare className="h-6 w-6" />}
				title="Choose a workspace to start chatting"
				description="Chat is scoped to a workspace so every answer is grounded in the documents linked to it."
				action={
					<Button type="button" onClick={onGoToWorkspaces}>
						Go to Workspaces
					</Button>
				}
			/>
		);
	}

	if (documentsLoading) {
		return (
			<div className="flex h-full flex-col p-6">
				<div className="mx-auto w-full max-w-3xl space-y-4">
					<Skeleton className="h-16 w-full rounded-xl" />
					<Skeleton className="h-28 w-full rounded-xl" />
					<Skeleton className="h-20 w-2/3 rounded-xl" />
				</div>
			</div>
		);
	}

	if (documents.length === 0) {
		return (
			<CenteredState
				icon={<Sparkles className="h-6 w-6" />}
				title="No documents linked to this workspace yet"
				description="No documents linked to this workspace yet. Click 'Manage Workspace Documents' to link files or upload documents."
				action={
					<div className="flex flex-wrap justify-center gap-2">
						<Button type="button" onClick={onManageDocuments}>
							Manage Workspace Documents
						</Button>
						<Button type="button" variant="outline" onClick={onGoToWorkspaces}>
							View workspaces
						</Button>
					</div>
				}
			/>
		);
	}

	const noReadyDocuments = readyDocuments.length === 0;
	const inputDisabled =
		!activeSessionId || pending?.status === "loading" || noReadyDocuments;

	return (
		<div className="flex h-full min-h-0 flex-col">
			<div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-4 py-3 md:px-6">
				<div className="min-w-0">
					<div className="flex items-center gap-2">
						<h1 className="truncate text-sm font-semibold text-foreground">
							{workspace.name}
						</h1>
						<Badge variant="success">{readyDocuments.length} ready</Badge>
						{activeDocuments.length > 0 ? (
							<Badge variant="warning">{activeDocuments.length} processing</Badge>
						) : null}
					</div>
					<p className="truncate text-xs text-muted-foreground">
						{activeSession ? activeSession.title ?? "" : "Workspace-scoped document chat"}
					</p>
				</div>

				<div className="flex items-center gap-2">
					<select
						value={activeSessionId ?? ""}
						onChange={(event) => {
							onActiveSessionChange(event.target.value || null);
							setPending(null);
							setInput("");
						}}
						disabled={!sessions.data || sessions.data.length === 0}
						className="h-9 max-w-[220px] rounded-lg border border-border bg-secondary/60 px-2 text-xs text-foreground focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-50"
						aria-label="Select chat session"
					>
						{sessions.data && sessions.data.length > 0 ? (
							sessions.data.map((session, index) => (
								<option key={session.id} value={session.id}>
									{session.title || `Session ${index + 1}`} ·{" "}
									{formatRelative(session.created_at)}
								</option>
							))
						) : (
							<option value="">No sessions</option>
						)}
					</select>
					{sessionCost !== null && activeSessionId ? (
						<Badge variant="secondary">
							${sessionCost.toFixed(4)}
						</Badge>
					) : null}
					<Button
						type="button"
						size="sm"
						variant="outline"
						onClick={startSession}
						disabled={createSession.isPending}
					>
						{createSession.isPending ? (
							<Loader2 className="h-3.5 w-3.5 animate-spin" />
						) : (
							<Plus className="h-3.5 w-3.5" />
						)}
						New chat
					</Button>
				</div>
			</div>

			<div className="min-h-0 flex-1 overflow-y-auto">
				<div className="mx-auto flex w-full max-w-3xl flex-col gap-4 px-4 py-5 md:px-6">
					{activeDocuments.length > 0 ? (
						<div className="flex items-start gap-2 rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2.5 text-xs text-amber-200">
							<RefreshCw className="mt-0.5 h-3.5 w-3.5 shrink-0 animate-spin" />
							<p>
								{activeDocuments.length} linked document
								{activeDocuments.length === 1 ? " is" : "s are"} currently being
								processed. Answers will update as indexing completes.
							</p>
						</div>
					) : null}

					{noReadyDocuments ? (
						<div className="flex items-start gap-2 rounded-lg border border-border bg-card px-3 py-2.5 text-xs text-muted-foreground">
							<AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
							<p>
								This workspace has no ready documents. Link or reprocess a
								document before asking a question.
							</p>
						</div>
					) : null}

					{!activeSessionId ? (
						<div className="rounded-xl border border-dashed border-border bg-card/40 px-6 py-12 text-center">
							<MessageSquare className="mx-auto h-7 w-7 text-muted-foreground" />
							<p className="mt-3 text-sm font-medium">No conversation selected</p>
							<p className="mt-1 text-xs text-muted-foreground">
								Start a new chat session for this workspace. Sessions keep their
								own history.
							</p>
							<Button
								type="button"
								className="mt-4"
								onClick={startSession}
								disabled={createSession.isPending}
							>
								{createSession.isPending ? (
									<Loader2 className="h-4 w-4 animate-spin" />
								) : (
									<Plus className="h-4 w-4" />
								)}
								Start conversation
							</Button>
						</div>
					) : messages.isLoading ? (
						<div className="space-y-4">
							<Skeleton className="ml-auto h-16 w-2/3 rounded-xl" />
							<Skeleton className="h-24 w-4/5 rounded-xl" />
						</div>
					) : messages.isError ? (
						<div className="rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-center">
							<p className="text-sm text-red-300">Could not load messages.</p>
							<Button
								type="button"
								variant="outline"
								size="sm"
								className="mt-3"
								onClick={() => messages.refetch()}
							>
								Try again
							</Button>
						</div>
					) : chatMessages.length === 0 && pending?.status !== "error" ? (
						<div className="py-12 text-center">
							<div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-primary/10 text-primary">
								<Sparkles className="h-5 w-5" />
							</div>
							<p className="mt-4 text-sm font-medium">
								Ask a question about this workspace
							</p>
							<p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-muted-foreground">
								Answers are grounded in ready documents and include clickable
								citations. Click a citation to inspect its source and jump to the
								cited page.
							</p>
						</div>
					) : (
						chatMessages.map((message) => (
							<MessageItem
								key={message.id}
								message={message}
								onCitationClick={onOpenCitation}
							/>
						))
					)}

					{pending?.status === "loading" ? (
						<div className="flex gap-3">
							<div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-primary/30 bg-primary/10 text-primary">
								<Bot className="h-4 w-4" />
							</div>
							<div className="rounded-xl border border-border bg-card px-4 py-3">
								<div className="flex items-center gap-1.5">
									<span className="h-1.5 w-1.5 rounded-full bg-primary animate-pulse-soft" />
									<span
										className="h-1.5 w-1.5 rounded-full bg-primary animate-pulse-soft"
										style={{ animationDelay: "150ms" }}
									/>
									<span
										className="h-1.5 w-1.5 rounded-full bg-primary animate-pulse-soft"
										style={{ animationDelay: "300ms" }}
									/>
									<span className="ml-1 text-xs text-muted-foreground">
										Searching documents and composing an answer…
									</span>
								</div>
							</div>
						</div>
					) : null}

					{pending?.status === "error" ? (
						<div className="space-y-2">
							<div className="flex justify-end gap-3">
								<div className="max-w-[85%] rounded-xl border border-primary/30 bg-primary/15 px-4 py-3 text-sm">
									<p className="whitespace-pre-wrap break-words">
										{pending.content}
									</p>
								</div>
							</div>
							<div className="flex flex-wrap items-center gap-2 rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-200">
								<AlertTriangle className="h-3.5 w-3.5" />
								<span className="flex-1">{pending.error}</span>
								<Button
									type="button"
									size="sm"
									variant="outline"
									onClick={retry}
									disabled={sendMessage.isPending}
								>
									<RefreshCw className="h-3.5 w-3.5" />
									Retry Question
								</Button>
							</div>
						</div>
					) : null}
					<div ref={bottomRef} />
				</div>
			</div>

			<div className="shrink-0 border-t border-border bg-background/90 p-3 backdrop-blur md:p-4">
				<div className="mx-auto w-full max-w-3xl">
					<div className="flex items-end gap-2 rounded-xl border border-border bg-card p-2 focus-within:border-primary/50 focus-within:ring-2 focus-within:ring-primary/20">
						<Textarea
							value={input}
							onChange={(event) => setInput(event.target.value)}
							onKeyDown={(event) => {
								if (event.key === "Enter" && !event.shiftKey) {
									event.preventDefault();
									submit();
								}
							}}
							placeholder={
								noReadyDocuments
									? "Waiting for a ready document before chatting…"
									: !activeSessionId
										? "Start a conversation to ask a question…"
										: "Ask a question about the documents in this workspace…"
							}
							disabled={inputDisabled}
							rows={1}
							maxLength={4000}
							className="min-h-[40px] border-0 bg-transparent px-2 py-2 shadow-none focus-visible:ring-0"
						/>
						<select
							value={selectedModel}
							onChange={(event) => setSelectedModel(event.target.value)}
							disabled={inputDisabled}
							className="h-9 rounded-lg border border-border bg-secondary/60 px-2 text-xs text-foreground focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-50"
						>
							<option value="gpt-5">gpt-5</option>
							<option value="gpt-5-mini">gpt-5-mini</option>
							<option value="gpt-5.4-mini">gpt-5.4-mini</option>
						</select>
						<Button
							type="button"
							size="icon"
							onClick={submit}
							disabled={
								inputDisabled || pending?.status === "loading" || !input.trim()
							}
							aria-label="Send question"
						>
							{pending?.status === "loading" ? (
								<Loader2 className="h-4 w-4 animate-spin" />
							) : (
								<ArrowUp className="h-4 w-4" />
							)}
						</Button>
					</div>
					<div className="mt-1.5 flex items-center justify-between px-1 text-[10px] text-muted-foreground">
						<span>
							Enter to send · Shift+Enter for a new line · Answers cite sources
						</span>
						<span className={cn(input.length > 3800 && "text-amber-400")}>
							{input.length}/4000
						</span>
					</div>
				</div>
			</div>
		</div>
	);
}

function CenteredState({
	icon,
	title,
	description,
	action,
}: {
	icon: React.ReactNode;
	title: string;
	description: string;
	action: React.ReactNode;
}) {
	return (
		<div className="flex h-full items-center justify-center p-6">
			<div className="w-full max-w-lg rounded-2xl border border-border bg-card p-8 text-center shadow-2xl">
				<div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-primary/10 text-primary">
					{icon}
				</div>
				<h2 className="mt-4 text-base font-semibold text-foreground">{title}</h2>
				<p className="mt-2 text-sm leading-relaxed text-muted-foreground">
					{description}
				</p>
				<div className="mt-5">{action}</div>
			</div>
		</div>
	);
}

function describeChatError(error: unknown): string {
	if (error instanceof ApiError) {
		if (error.code === "no_ready_documents") {
			return "This workspace has no ready documents. Link a ready document and try again.";
		}
		if (error.code === "chat_session_busy") {
			return "This conversation is busy with another question. Retry in a moment.";
		}
		if (error.code === "llm_error") {
			return "The answer model failed. Your question was not saved. Retry the question.";
		}
		if (error.status === 0) {
			return "The backend could not be reached. Check that the API is running.";
		}
		return error.message;
	}
	return "The question could not be sent. Retry without retyping it.";
}
