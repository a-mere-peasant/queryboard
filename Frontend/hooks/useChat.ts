"use client";

import {
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from "@tanstack/react-query";

import {
  API_PREFIX,
  apiPage,
  apiRequest,
  ApiError,
} from "@/lib/api-client";
import type {
  ApiErrorEnvelope,
  ChatAnswer,
  ChatMessage,
  ChatSession,
} from "@/types/api";

const messagesKey = (sessionId: string) => ["chat-messages", sessionId] as const;
const sessionsKey = (workspaceId: string) =>
  ["chat-sessions", workspaceId] as const;

export function useChatSessions(workspaceId: string | null) {
  return useQuery({
    queryKey: sessionsKey(workspaceId ?? "none"),
    queryFn: async () => {
      const page = await apiPage<ChatSession>(
        `/v1/workspaces/${workspaceId}/chat-sessions`,
        { limit: 200 },
      );
      return page.items;
    },
    enabled: Boolean(workspaceId),
  });
}

export function useCreateChatSession(workspaceId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (title?: string) =>
      apiRequest<ChatSession>(`/v1/workspaces/${workspaceId}/chat-sessions`, {
        method: "POST",
        json: { title: title ?? null },
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: sessionsKey(workspaceId) });
    },
  });
}

export function useChatMessages(sessionId: string | null) {
  return useQuery({
    queryKey: messagesKey(sessionId ?? "none"),
    queryFn: async () => {
      const page = await apiPage<ChatMessage>(
        `/v1/chat-sessions/${sessionId}/messages`,
        { limit: 200 },
      );
      return page.items;
    },
    enabled: Boolean(sessionId),
  });
}

interface SendVariables {
  content: string;
  tempId: string;
  model?: string;
}

function optimisticUserMessage(
  sessionId: string,
  content: string,
  tempId: string,
): ChatMessage {
  return {
    id: tempId,
    session_id: sessionId,
    role: "user",
    content,
    sources: null,
    created_at: new Date().toISOString(),
    isOptimistic: true,
  };
}

function applyAnswer(
  queryClient: QueryClient,
  sessionId: string,
  tempId: string,
  answer: ChatAnswer,
) {
  const current = queryClient.getQueryData<ChatMessage[]>(messagesKey(sessionId)) ?? [];
  const withoutOptimistic = current.filter((message) => message.id !== tempId);
  queryClient.setQueryData<ChatMessage[]>(messagesKey(sessionId), [
    ...withoutOptimistic.filter(
      (message) =>
        message.id !== answer.user_message.id &&
        message.id !== answer.assistant_message.id,
    ),
    answer.user_message,
    answer.assistant_message,
  ]);
}

export function useSendMessage(sessionId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ content, tempId, model }: SendVariables) => {
      let response: Response;
      try {
        response = await fetch(
          `${API_PREFIX}/v1/chat-sessions/${sessionId}/messages`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ content, model }),
          }
        );
      } catch (exc) {
        throw new ApiError("The backend could not be reached. Check that the API is running.", {
          code: "request_failed",
          status: 0,
        });
      }

      if (!response.ok) {
        let message = `Request failed with status ${response.status}`;
        let code = "request_failed";
        try {
          const envelope = (await response.json()) as ApiErrorEnvelope;
          message = envelope.error?.message ?? message;
          code = envelope.error?.code ?? code;
        } catch {
          // ignore malformed error body
        }
        throw new ApiError(message, { code, status: response.status });
      }

      // Try to read the response as an SSE stream. If the proxy (e.g. Next.js
      // rewrites) locks or buffers the body, fall back to reading the full
      // text and parsing SSE events from it.
      let reader: ReadableStreamDefaultReader<Uint8Array> | null = null;
      try {
        reader = response.body?.getReader() ?? null;
      } catch {
        reader = null;
      }
      const decoder = new TextDecoder();
      let buffer = "";
      let answer: ChatAnswer | null = null;
      let followUpMessage: ChatMessage | null = null;
      let streamErrorCode: string | null = null;
      let streamErrorMessage: string | null = null;
      let streamErrorStatus: number | null = null;

      const flush = (chunk: string) => {
        buffer += chunk;
        const parts = buffer.split("\n\n");
        buffer = parts.pop()!;
        for (const part of parts) {
          let event = "";
          let data = "";
          for (const line of part.split("\n")) {
            if (line.startsWith("event:")) {
              event = line.slice("event:".length).trim();
            } else if (line.startsWith("data:")) {
              data = line.slice("data:".length).trim();
            }
          }
          if (!data) continue;
          try {
            if (event === "done") {
              answer = JSON.parse(data);
            } else if (event === "follow_up") {
              const parsed = JSON.parse(data);
              followUpMessage = parsed.message ?? null;
            } else if (event === "error") {
              const parsed = JSON.parse(data);
              streamErrorCode = parsed.code ?? null;
              streamErrorMessage = parsed.message ?? null;
              streamErrorStatus = parsed.status ?? null;
            }
          } catch {
            // ignore malformed SSE data
          }
        }
      };

      if (reader) {
        try {
          while (true) {
            const { value, done: doneReading } = await reader.read();
            if (doneReading) break;
            flush(decoder.decode(value, { stream: true }));
          }
        } catch (exc) {
          console.error(
            "[useSendMessage] SSE stream read interrupted for session",
            sessionId,
            exc,
          );
          throw new ApiError(
            streamErrorMessage ?? "The connection to the backend was interrupted.",
            {
              code: streamErrorCode ?? "request_failed",
              status: streamErrorStatus ?? 0,
            }
          );
        }
      } else {
        // Fallback: read the full body and parse SSE events from it.
        try {
          const text = await response.text();
          flush(text);
        } catch {
          console.error(
            "[useSendMessage] Failed to read response body for session",
            sessionId,
          );
          throw new ApiError("The answer could not be read.", {
            code: "request_failed",
            status: 0,
          });
        }
      }
      flush(decoder.decode());

      if (streamErrorMessage) {
        console.error(
          "[useSendMessage] LLM stream reported an error for session",
          sessionId,
          { code: streamErrorCode, status: streamErrorStatus, message: streamErrorMessage },
        );
        throw new ApiError(streamErrorMessage, {
          code: streamErrorCode ?? "request_failed",
          status: streamErrorStatus ?? 0,
        });
      }
      if (!answer) {
        console.error(
          "[useSendMessage] No answer parsed from LLM stream for session",
          sessionId,
          "raw buffer:",
          buffer,
        );
        throw new ApiError("The answer could not be read.", {
          code: "request_failed",
          status: 0,
        });
      }
      return { answer, followUpMessage };
    },
    onMutate: async ({ content, tempId }) => {
      await queryClient.cancelQueries({ queryKey: messagesKey(sessionId) });
      const previous =
        queryClient.getQueryData<ChatMessage[]>(messagesKey(sessionId)) ?? [];
      queryClient.setQueryData<ChatMessage[]>(messagesKey(sessionId), [
        ...previous,
        optimisticUserMessage(sessionId, content, tempId),
      ]);
      return { previous };
    },
    onError: (_error, _variables, context) => {
      if (context?.previous) {
        queryClient.setQueryData(messagesKey(sessionId), context.previous);
      }
    },
    onSuccess: (result, variables) => {
      applyAnswer(queryClient, sessionId, variables.tempId, result.answer);
      if (result.followUpMessage) {
        const current =
          queryClient.getQueryData<ChatMessage[]>(messagesKey(sessionId)) ?? [];
        queryClient.setQueryData<ChatMessage[]>(messagesKey(sessionId), [
          ...current,
          result.followUpMessage,
        ]);
      }
    },
  });
}
