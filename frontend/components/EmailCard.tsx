"use client";

import type { ClaimEmail } from "@/lib/types";

interface EmailCardProps {
  email: ClaimEmail;
  disabled?: boolean;
  onIncorporate: () => void;
}

function formatDateTime(isoDate: string | null): string {
  if (!isoDate) {
    return "Received time unavailable";
  }

  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit"
  }).format(new Date(isoDate));
}

export function EmailCard({ email, disabled = false, onIncorporate }: EmailCardProps) {
  return (
    <section className="email-card">
      <div className="meta-row">
        <div>
          <div className="eyebrow">Customer reply</div>
          <h3 className="chat-pane__title" style={{ marginTop: 14 }}>
            {email.subject}
          </h3>
          <p className="claim-link__subtitle">
            {email.from} · {formatDateTime(email.receivedAt)}
          </p>
        </div>
        <button className="cta ghost-button" type="button" onClick={onIncorporate} disabled={disabled}>
          Incorporate reply
        </button>
      </div>

      <p className="claim-link__subtitle" style={{ marginTop: 16 }}>
        {email.preview}
      </p>
      <p className="email-card__body">{email.body}</p>
    </section>
  );
}
