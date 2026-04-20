import type { ChatStreamEvent, ClaimMessage, ToolCallEvent } from "@/lib/types";

type SseHandler = (event: ChatStreamEvent) => void;

function parsePayload(raw: string): unknown {
  try {
    return JSON.parse(raw);
  } catch {
    return raw;
  }
}

function toToolCallEvent(payload: unknown): ToolCallEvent {
  if (typeof payload === "object" && payload !== null) {
    const record = payload as Record<string, unknown>;
    const phase = record.phase === "end" ? "end" : undefined;
    const status = record.status === "end" ? "end" : phase ?? "start";

    return {
      id: typeof record.id === "string" ? record.id : undefined,
      name: typeof record.name === "string" ? record.name : "tool_call",
      status,
      detail:
        typeof record.detail === "string"
          ? record.detail
          : typeof record.result === "string"
            ? record.result
            : undefined
    };
  }

  return {
    name: "tool_call",
    status: "start",
    detail: typeof payload === "string" ? payload : undefined
  };
}

function toMessage(payload: unknown): ClaimMessage {
  if (typeof payload === "object" && payload !== null) {
    const record = payload as Record<string, unknown>;

    return {
      id: typeof record.id === "string" ? record.id : "assistant-message",
      role:
        record.role === "user" || record.role === "system" ? record.role : "assistant",
      content: typeof record.content === "string" ? record.content : "",
      createdAt:
        typeof record.createdAt === "string"
          ? record.createdAt
          : new Date().toISOString()
    };
  }

  return {
    id: "assistant-message",
    role: "assistant",
    content: typeof payload === "string" ? payload : "",
    createdAt: new Date().toISOString()
  };
}

function toStreamEvent(eventName: string, payload: unknown): ChatStreamEvent {
  switch (eventName) {
    case "token":
      if (typeof payload === "object" && payload !== null) {
        const record = payload as Record<string, unknown>;

        return {
          type: "token",
          token:
            typeof record.token === "string"
              ? record.token
              : typeof record.delta === "string"
                ? record.delta
                : ""
        };
      }

      return {
        type: "token",
        token: typeof payload === "string" ? payload : ""
      };

    case "message":
      return {
        type: "message",
        message: toMessage(payload)
      };

    case "tool_call":
      return {
        type: "tool_call",
        toolCall: toToolCallEvent(payload)
      };

    case "error":
      return {
        type: "error",
        error: typeof payload === "string" ? payload : "Streaming error"
      };

    case "done":
      return { type: "done" };

    default:
      return {
        type: "token",
        token: typeof payload === "string" ? payload : ""
      };
  }
}

export async function readEventStream(
  response: Response,
  onEvent: SseHandler
): Promise<void> {
  if (!response.body) {
    onEvent({ type: "error", error: "No event stream body received." });
    return;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();

  let buffer = "";
  let currentEvent = "message";
  let currentData = "";

  const flush = () => {
    if (!currentData.trim()) {
      currentEvent = "message";
      currentData = "";
      return;
    }

    const payload = parsePayload(currentData.trim());
    onEvent(toStreamEvent(currentEvent, payload));

    currentEvent = "message";
    currentData = "";
  };

  while (true) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value ?? new Uint8Array(), { stream: !done });

    const lines = buffer.split(/\r?\n/);
    buffer = lines.pop() ?? "";

    for (const line of lines) {
      if (!line.trim()) {
        flush();
        continue;
      }

      if (line.startsWith("event:")) {
        currentEvent = line.slice(6).trim();
        continue;
      }

      if (line.startsWith("data:")) {
        currentData += `${line.slice(5).trim()}\n`;
      }
    }

    if (done) {
      if (buffer.trim()) {
        currentData += buffer.trim();
      }
      flush();
      break;
    }
  }
}
