import type { ReactNode } from "react";
import type { ClaimMessage } from "@/lib/types";
import { stripThinkBlocks } from "@/lib/chat-sanitize";

interface MessageBubbleProps {
  message: ClaimMessage;
}

function formatTimestamp(isoDate: string): string {
  return new Intl.DateTimeFormat("en-US", {
    hour: "numeric",
    minute: "2-digit"
  }).format(new Date(isoDate));
}

function renderAssistantContent(content: string): ReactNode {
  const lines = content.split(/\r?\n/);
  const blocks: ReactNode[] = [];
  let paragraph: string[] = [];
  let unorderedList: string[] = [];
  let orderedList: string[] = [];

  const flushParagraph = () => {
    if (!paragraph.length) {
      return;
    }
    blocks.push(
      <p key={`p-${blocks.length}`} className="message-bubble__paragraph">
        {paragraph.join(" ")}
      </p>
    );
    paragraph = [];
  };

  const flushUnorderedList = () => {
    if (!unorderedList.length) {
      return;
    }
    blocks.push(
      <ul key={`ul-${blocks.length}`} className="message-bubble__list">
        {unorderedList.map((item, index) => (
          <li key={`ul-item-${index}`}>{item}</li>
        ))}
      </ul>
    );
    unorderedList = [];
  };

  const flushOrderedList = () => {
    if (!orderedList.length) {
      return;
    }
    blocks.push(
      <ol key={`ol-${blocks.length}`} className="message-bubble__list">
        {orderedList.map((item, index) => (
          <li key={`ol-item-${index}`}>{item}</li>
        ))}
      </ol>
    );
    orderedList = [];
  };

  for (const rawLine of lines) {
    const line = rawLine.trim();

    if (!line) {
      flushParagraph();
      flushUnorderedList();
      flushOrderedList();
      continue;
    }

    const unorderedMatch = line.match(/^[-*]\s+(.*)$/);
    if (unorderedMatch) {
      flushParagraph();
      flushOrderedList();
      unorderedList.push(unorderedMatch[1]);
      continue;
    }

    const orderedMatch = line.match(/^\d+\.\s+(.*)$/);
    if (orderedMatch) {
      flushParagraph();
      flushUnorderedList();
      orderedList.push(orderedMatch[1]);
      continue;
    }

    flushUnorderedList();
    flushOrderedList();
    paragraph.push(line);
  }

  flushParagraph();
  flushUnorderedList();
  flushOrderedList();

  return blocks.length ? blocks : content;
}

export function MessageBubble({ message }: MessageBubbleProps) {
  const roleLabel = message.role === "assistant" ? "Agent" : message.role;
  const content = message.role === "assistant" ? stripThinkBlocks(message.content) : message.content;

  return (
    <article className={`message-bubble message-bubble--${message.role}`}>
      <div className="message-bubble__meta">
        <span>{roleLabel}</span>
        <span>{formatTimestamp(message.createdAt)}</span>
      </div>
      <div className="message-bubble__content">
        {content
          ? message.role === "assistant"
            ? renderAssistantContent(content)
            : content
          : message.pending
            ? "Thinking..."
            : ""}
      </div>
    </article>
  );
}
