"use client";

import type { FormEvent } from "react";
import { useEffect, useState } from "react";
import {
  getClaimFileUrl,
  incorporateEmail,
  streamClaimMessage
} from "@/lib/api";
import type { ClaimDetail, ClaimMessage, ToolCallEvent } from "@/lib/types";
import { EmailCard } from "@/components/EmailCard";
import { MessageBubble } from "@/components/MessageBubble";
import { ThinkingIndicator } from "@/components/ThinkingIndicator";

interface ChatPaneProps {
  claim: ClaimDetail;
}

function createMessageId() {
  return `msg-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

function summarizeStatus(status: string): string {
  return status.replaceAll("_", " ");
}

export function ChatPane({ claim }: ChatPaneProps) {
  const [detail, setDetail] = useState(claim);
  const [messages, setMessages] = useState<ClaimMessage[]>(claim.messages);
  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [toolCalls, setToolCalls] = useState<ToolCallEvent[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [filesOpen, setFilesOpen] = useState(false);

  useEffect(() => {
    setDetail(claim);
    setMessages(claim.messages);
    setToolCalls([]);
    setError(null);
    setFilesOpen(false);
  }, [claim]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const trimmedInput = input.trim();
    if (!trimmedInput || isStreaming) {
      return;
    }

    const userMessage: ClaimMessage = {
      id: createMessageId(),
      role: "user",
      content: trimmedInput,
      createdAt: new Date().toISOString()
    };
    const assistantMessageId = createMessageId();

    setInput("");
    setError(null);
    setIsStreaming(true);
    setToolCalls([]);
    setMessages((current) => [
      ...current,
      userMessage,
      {
        id: assistantMessageId,
        role: "assistant",
        content: "",
        createdAt: new Date().toISOString(),
        pending: true
      }
    ]);

    try {
      await streamClaimMessage(claim.id, trimmedInput, (streamEvent) => {
        switch (streamEvent.type) {
          case "token":
            setMessages((current) =>
              current.map((message) =>
                message.id === assistantMessageId
                  ? {
                      ...message,
                      content: `${message.content}${streamEvent.token}`
                    }
                  : message
              )
            );
            break;

          case "message":
            setMessages((current) =>
              current.map((message) =>
                message.id === assistantMessageId
                  ? {
                      ...streamEvent.message,
                      id: assistantMessageId,
                      pending: false
                    }
                  : message
              )
            );
            break;

          case "tool_call":
            setToolCalls((current) => [...current, streamEvent.toolCall]);
            break;

          case "error":
            setError(streamEvent.error);
            break;

          case "done":
            setMessages((current) =>
              current.map((message) =>
                message.id === assistantMessageId
                  ? {
                      ...message,
                      pending: false
                    }
                  : message
              )
            );
            setIsStreaming(false);
            break;
        }
      });
    } catch {
      setError("Unable to reach the claim chat endpoint.");
    } finally {
      setIsStreaming(false);
      setMessages((current) =>
        current.map((message) =>
          message.id === assistantMessageId
            ? {
                ...message,
                pending: false
              }
            : message
        )
      );
    }
  }

  async function handleIncorporateEmail() {
    setError(null);
    try {
      const detail = await incorporateEmail(claim.id);

      if (!detail) {
        setError("No updated claim state was returned after incorporating the customer reply.");
        return;
      }

      setDetail(detail);
      setMessages(detail.messages);
    } catch {
      setError("Unable to incorporate the customer reply.");
    }
  }

  return (
    <section className="panel content">
      <div className="chat-pane">
        <header className="chat-pane__header">
          <div className="chat-pane__grid">
            <div>
              <span className="eyebrow">Claim workspace</span>
              <h1 className="chat-pane__title" style={{ marginTop: 14 }}>
                {detail.id} · {detail.claimantName}
              </h1>
              {detail.vehicleLabel ? (
                <p className="claim-link__subtitle">{detail.vehicleLabel}</p>
              ) : null}
            </div>
            <div className="chat-pane__actions">
              <button className="cta ghost-button" type="button" onClick={() => setFilesOpen(true)}>
                Files
              </button>
              <span
                className="status-badge"
                data-tone={
                  detail.status === "complete"
                    ? "success"
                    : detail.status === "needs_review"
                      ? "danger"
                      : "warning"
                }
              >
                {summarizeStatus(detail.status)}
              </span>
            </div>
          </div>

          <div className="chat-pane__facts">
            <span className="fact-chip">Loss date {detail.lossDate || "unavailable"}</span>
            <span className="fact-chip">Processing {detail.processingState}</span>
            <span className="fact-chip">
              {detail.pendingEmail ? "Unread customer reply pending" : "No pending customer reply"}
            </span>
            {detail.missingDocs.length > 0 ? (
              <span className="fact-chip">Missing {detail.missingDocs.join(", ")}</span>
            ) : null}
          </div>
        </header>

        {detail.issues.length > 0 ? (
          <div className="chat-pane__issues">
            <p className="eyebrow" style={{ marginTop: 18 }}>
              Current issues
            </p>
            <ul className="issue-list">
              {detail.issues.map((issue) => (
                <li key={issue}>{issue}</li>
              ))}
            </ul>
          </div>
        ) : null}

        <div className="chat-pane__stream">
          {detail.pendingEmail ? (
            <EmailCard email={detail.pendingEmail} onIncorporate={handleIncorporateEmail} />
          ) : null}

          <ThinkingIndicator active={isStreaming} toolCalls={toolCalls} />

          {messages.map((message) => (
            <MessageBubble key={message.id} message={message} />
          ))}
        </div>

        <form className="chat-pane__composer" onSubmit={handleSubmit}>
          <input
            className="composer-input"
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder="Ask about conflicts, extracted fields, or next recommended action..."
          />
          <button className="cta" type="submit" disabled={isStreaming}>
            {isStreaming ? "Streaming..." : "Send"}
          </button>
          {error ? <p className="error-text">{error}</p> : null}
        </form>

        {filesOpen ? (
          <div
            className="files-modal__backdrop"
            onClick={() => setFilesOpen(false)}
            role="presentation"
          >
            <div
              className="files-modal panel"
              onClick={(event) => event.stopPropagation()}
              role="dialog"
              aria-modal="true"
            >
              <div className="files-modal__header">
                <div>
                  <span className="eyebrow">Source files</span>
                  <h2 className="chat-pane__title" style={{ marginTop: 14 }}>
                    {detail.id} documents
                  </h2>
                </div>
                <button className="cta ghost-button" type="button" onClick={() => setFilesOpen(false)}>
                  Close
                </button>
              </div>
              <div className="files-list">
                {detail.availableFiles.map((file) => (
                  <a
                    key={file.name}
                    className="files-list__item"
                    href={getClaimFileUrl(detail.id, file.name)}
                    target="_blank"
                    rel="noreferrer"
                  >
                    <strong>{file.name}</strong>
                    <span className="muted">{file.kind.toUpperCase()}</span>
                  </a>
                ))}
              </div>
            </div>
          </div>
        ) : null}
      </div>
    </section>
  );
}
