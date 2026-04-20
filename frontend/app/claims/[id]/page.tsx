import { notFound } from "next/navigation";
import { ChatPane } from "@/components/ChatPane";
import { ClaimSidebar } from "@/components/ClaimSidebar";
import { getClaim, getClaims } from "@/lib/api";

interface ClaimDetailPageProps {
  params: Promise<{
    id: string;
  }>;
}

export default async function ClaimDetailPage({ params }: ClaimDetailPageProps) {
  const { id } = await params;

  const [claims, claim] = await Promise.all([getClaims(), getClaim(id)]);

  if (!claim) {
    notFound();
  }

  return (
    <main className="shell">
      <div className="claim-shell">
        <ClaimSidebar claims={claims} selectedClaimId={claim.id} />
        <ChatPane claim={claim} />
      </div>
    </main>
  );
}
