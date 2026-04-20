"use client";

import type { ToolCallEvent } from "@/lib/types";

interface ThinkingIndicatorProps {
  active: boolean;
  toolCalls: ToolCallEvent[];
}

export function ThinkingIndicator({ active, toolCalls }: ThinkingIndicatorProps) {
  if (!active && toolCalls.length === 0) {
    return null;
  }

  return (
    <section className="thinking-indicator" aria-live="polite">
      <div className="thinking-indicator__pulse">
        {active ? "Thinking through the claim" : "Recent tool activity"}
      </div>
      <div className="thinking-indicator__tools">
        {toolCalls.map((toolCall, index) => (
          <span
            key={`${toolCall.name}-${toolCall.status}-${index}`}
            className="tool-chip"
            data-state={toolCall.status === "end" ? "done" : "running"}
          >
            {toolCall.name}
            <strong>{toolCall.status}</strong>
          </span>
        ))}
      </div>
    </section>
  );
}
