import Link from "next/link";
import { ClaimSidebar } from "@/components/ClaimSidebar";
import { getClaims } from "@/lib/api";

export default async function ClaimsIndexPage() {
  const claims = await getClaims();
  const firstClaim = claims[0];

  return (
    <main className="shell">
      <div className="claim-shell">
        <ClaimSidebar claims={claims} />

        <section className="panel content">
          <div className="content__header">
            <span className="eyebrow">Claim chat surface</span>
            <h1 className="chat-pane__title" style={{ marginTop: 14 }}>
              Select a claim to open the workspace
            </h1>
            <p className="claim-link__subtitle">
              Open a claim to inspect the current API-backed workspace and continue the customer-facing chat.
            </p>
          </div>

          <div className="empty-state">
            <div className="empty-state__card">
              <p className="muted">
                The claims list is server-rendered and the per-claim workspace lives on `/claims/[id]`.
              </p>
              {firstClaim ? (
                <Link href={`/claims/${firstClaim.id}`} className="cta" style={{ marginTop: 18 }}>
                  Open {firstClaim.id}
                </Link>
              ) : (
                <p className="error-text">No claims returned from the API.</p>
              )}
            </div>
          </div>
        </section>
      </div>
    </main>
  );
}
