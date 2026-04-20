import Link from "next/link";
import type { ClaimSummary } from "@/lib/types";

interface ClaimSidebarProps {
  claims: ClaimSummary[];
  selectedClaimId?: string;
}

function formatDate(isoDate: string): string {
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric"
  }).format(new Date(isoDate));
}

function getStatusTone(status: string): "default" | "success" | "warning" | "danger" {
  if (status === "complete") {
    return "success";
  }

  if (status === "incomplete" || status === "processing") {
    return "warning";
  }

  if (status === "needs_review") {
    return "danger";
  }

  return "default";
}

function formatStatus(status: string): string {
  return status.replaceAll("_", " ");
}

export function ClaimSidebar({ claims, selectedClaimId }: ClaimSidebarProps) {
  return (
    <aside className="panel sidebar">
      <div className="sidebar__header">
        <span className="eyebrow">Adjuster caseload</span>
        <h1 className="chat-pane__title" style={{ marginTop: 14 }}>
          Claims inbox
        </h1>
        <p className="claim-link__subtitle">
          Review live claim state, pending customer replies, and document-backed chat history.
        </p>
      </div>

      <div className="sidebar__list">
        {claims.map((claim) => {
          const selected = claim.id === selectedClaimId;
          const tone = getStatusTone(claim.status);

          return (
            <Link
              key={claim.id}
              href={`/claims/${claim.id}`}
              className={`claim-link${selected ? " claim-link--active" : ""}`}
            >
              <div className="claim-link__row">
                <strong>{claim.id}</strong>
                <span className="status-badge" data-tone={tone}>
                  {formatStatus(claim.status)}
                </span>
              </div>

              <div>
                <h2 className="claim-link__title">{claim.claimantName}</h2>
                {claim.vehicleLabel ? (
                  <p className="claim-link__subtitle">{claim.vehicleLabel}</p>
                ) : null}
              </div>

              <div className="meta-row">
                <span className="muted">Updated {formatDate(claim.lastUpdatedAt)}</span>
                {claim.unreadEmailCount > 0 ? (
                  <span className="status-badge" data-tone="warning">
                    {claim.unreadEmailCount} unread email
                  </span>
                ) : null}
              </div>
            </Link>
          );
        })}
      </div>
    </aside>
  );
}
