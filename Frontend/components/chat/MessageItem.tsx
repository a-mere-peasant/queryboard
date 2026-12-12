"use client";

import * as React from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { Bot, User } from "lucide-react";

import { cn, formatRelative } from "@/lib/utils";
import { documentKind, documentLocationUnit } from "@/lib/documents";
import type { ChatMessage, Citation } from "@/types/api";

interface MessageItemProps {
	message: ChatMessage;
	onCitationClick: (citation: Citation) => void;
}

export function MessageItem({ message, onCitationClick }: MessageItemProps) {
	const isAssistant = message.role === "assistant";
	const sources = message.sources ?? [];
	const sourceByNumber = new Map(sources.map((source) => [source.number, source]));

	const citationAware = (children: React.ReactNode) =>
		injectCitations(children, sourceByNumber, onCitationClick);

	const markdownComponents: Components = {
		p: ({ children }) => (
			<p className="mb-3 last:mb-0 leading-relaxed">{citationAware(children)}</p>
		),
		ul: ({ children }) => (
			<ul className="mb-3 list-disc space-y-1 pl-5 last:mb-0">{children}</ul>
		),
		ol: ({ children }) => (
			<ol className="mb-3 list-decimal space-y-1 pl-5 last:mb-0">{children}</ol>
		),
		li: ({ children }) => (
			<li className="leading-relaxed">{citationAware(children)}</li>
		),
		h1: ({ children }) => (
			<h1 className="mb-2 mt-4 text-base font-semibold first:mt-0">
				{citationAware(children)}
			</h1>
		),
		h2: ({ children }) => (
			<h2 className="mb-2 mt-4 text-sm font-semibold first:mt-0">
				{citationAware(children)}
			</h2>
		),
		h3: ({ children }) => (
			<h3 className="mb-2 mt-4 text-sm font-semibold first:mt-0">
				{citationAware(children)}
			</h3>
		),
		blockquote: ({ children }) => (
			<blockquote className="mb-3 border-l-2 border-primary/50 pl-3 text-muted-foreground">
				{citationAware(children)}
			</blockquote>
		),
		strong: ({ children }) => (
			<strong className="font-semibold text-foreground">
				{citationAware(children)}
			</strong>
		),
		em: ({ children }) => <em className="italic">{citationAware(children)}</em>,
		a: ({ href, children }) => (
			<a
				href={href}
				target="_blank"
				rel="noreferrer"
				className="text-primary underline underline-offset-2"
			>
				{children}
			</a>
		),
		code: ({ children }) => (
			<code className="rounded bg-secondary px-1 py-0.5 font-mono text-[0.85em] text-primary">
				{children}
			</code>
		),
		pre: ({ children }) => (
			<pre className="mb-3 overflow-x-auto rounded-lg border border-border bg-[#0b0b0d] p-3 text-xs last:mb-0">
				{children}
			</pre>
		),
		table: ({ children }) => (
			<div className="mb-3 overflow-x-auto">
				<table className="w-full border-collapse text-xs">{children}</table>
			</div>
		),
		th: ({ children }) => (
			<th className="border border-border bg-secondary px-2 py-1.5 text-left font-semibold">
				{citationAware(children)}
			</th>
		),
		td: ({ children }) => (
			<td className="border border-border px-2 py-1.5">{citationAware(children)}</td>
		),
	};

	return (
		<div
			className={cn(
				"flex gap-3",
				isAssistant ? "justify-start" : "justify-end",
			)}
		>
			{isAssistant ? (
				<div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-primary/30 bg-primary/10 text-primary">
					<Bot className="h-4 w-4" />
				</div>
			) : null}

			<div
				className={cn(
					"min-w-0 max-w-[85%]",
					isAssistant ? "flex-1" : "order-first",
				)}
			>
				<div
					className={cn(
						"rounded-xl border px-4 py-3 text-sm",
						isAssistant
							? "border-border bg-card text-foreground"
							: "border-primary/30 bg-primary/15 text-foreground",
					)}
				>
					{isAssistant ? (
						<div className="prose-invert break-words">
							<ReactMarkdown
								remarkPlugins={[remarkGfm]}
								components={markdownComponents}
							>
								{message.content}
							</ReactMarkdown>
						</div>
					) : (
						<p className="whitespace-pre-wrap break-words leading-relaxed">
							{message.content}
						</p>
					)}
				</div>

				{isAssistant && sources.length > 0 ? (
					<div className="mt-2 flex flex-wrap items-center gap-1.5">
						<span className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
							Sources
						</span>
						{sources.map((source) => {
							const unit = documentLocationUnit(
								documentKind(null, source.filename),
							);
							return (
								<button
									key={source.chunk_id}
									type="button"
									onClick={() => onCitationClick(source)}
									className="inline-flex items-center gap-1 rounded-full border border-border bg-secondary/60 px-2 py-0.5 text-[10px] text-muted-foreground transition-colors hover:border-primary/40 hover:text-primary"
								>
									[{source.number}] {source.filename}
									{source.page
										? ` · ${unit === "slide" ? "s" : "p"}.${source.page}`
										: ""}
								</button>
							);
						})}
					</div>
				) : null}

				<p
					className={cn(
						"mt-1 text-[10px] text-muted-foreground",
						isAssistant ? "text-left" : "text-right",
					)}
				>
					{message.isOptimistic ? "Sending…" : formatRelative(message.created_at)}
				</p>
			</div>

			{!isAssistant ? (
				<div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-border bg-secondary text-muted-foreground">
					<User className="h-4 w-4" />
				</div>
			) : null}
		</div>
	);
}

function injectCitations(
	children: React.ReactNode,
	sources: Map<number, Citation>,
	onCitationClick: (citation: Citation) => void,
): React.ReactNode {
	return React.Children.map(children, (child) => {
		if (typeof child === "string") {
			return splitCitations(child, sources, onCitationClick);
		}
		if (React.isValidElement(child)) {
			const props = child.props as { children?: React.ReactNode };
			if (props.children === undefined) return child;
			return React.cloneElement(child, {
				...props,
				children: injectCitations(props.children, sources, onCitationClick),
			});
		}
		return child;
	});
}

function splitCitations(
	text: string,
	sources: Map<number, Citation>,
	onCitationClick: (citation: Citation) => void,
): React.ReactNode {
	const parts = text.split(/(\[\d+\])/g);
	return parts.map((part, index) => {
		const match = part.match(/^\[(\d+)\]$/);
		if (!match) return part;
		const number = Number(match[1]);
		const source = sources.get(number);
		if (!source) return part;
		const unit = documentLocationUnit(documentKind(null, source.filename));
		return (
			<button
				key={`${source.chunk_id}-${index}`}
				type="button"
				onClick={() => onCitationClick(source)}
				className="mx-0.5 inline-flex items-center rounded border border-primary/30 bg-primary/15 px-1 py-0 align-baseline text-[0.75em] font-semibold text-primary transition-colors hover:bg-primary/25"
				title={`${source.filename}${source.page ? ` · ${unit} ${source.page}` : ""}`}
			>
				[{number}]
			</button>
		);
	});
}
