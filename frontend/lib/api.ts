import { readEventStream } from "@/lib/sse";
import type {
  BackendClaimEmail,
  BackendClaimSnapshot,
  ChatStreamEvent,
  ClaimDetail,
  ClaimMessage,
  ClaimSummary,
  ProcessingState
} from "@/lib/types";

const SERVER_API_ORIGIN =
  process.env.API_ORIGIN ?? process.env.BACKEND_ORIGIN ?? "http://localhost:8000";
const CLIENT_API_PREFIX = "/api";

class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function getApiBase(): string {
  return typeof window === "undefined" ? SERVER_API_ORIGIN : CLIENT_API_PREFIX;
}

function buildUrl(path: string): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${getApiBase()}${normalizedPath}`;
}

async function requestJson<T>(path: string, init: RequestInit): Promise<T> {
  const response = await fetch(buildUrl(path), {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init.headers ?? {})
    },
    cache: "no-store"
  });

  if (!response.ok) {
    throw new ApiError(response.status, `Request failed with ${response.status}`);
  }

  return (await response.json()) as T;
}

function toVehicleLabel(snapshot: BackendClaimSnapshot): string {
  const vin = snapshot.extracted_fields.vin?.value;
  return vin ? `VIN ${vin}` : "";
}

function toLossDate(snapshot: BackendClaimSnapshot): string {
  return snapshot.extracted_fields.date_of_loss?.normalized_value ?? "";
}

function toChatMessages(snapshot: BackendClaimSnapshot): ClaimMessage[] {
  return snapshot.messages.map((message) => ({
    id: message.id,
    role: message.role,
    content: message.content,
    createdAt: message.created_at
  }));
}

function toPendingEmail(email: BackendClaimEmail | undefined): ClaimDetail["pendingEmail"] {
  if (!email) {
    return null;
  }

  return {
    id: String(email.id),
    subject: email.subject ?? email.filename,
    from: email.sender ?? email.filename,
    receivedAt: null,
    preview: email.body_preview,
    body: email.body,
    processedAt: email.processed_at
  };
}

function normalizeClaim(
  snapshot: BackendClaimSnapshot,
  processingState: ProcessingState = snapshot.status === "processing" ? "activating" : "ready"
): ClaimDetail {
  return {
    id: snapshot.claim_id,
    claimantName: snapshot.claimant_name ?? snapshot.claim_id,
    vehicleLabel: toVehicleLabel(snapshot),
    lossDate: toLossDate(snapshot),
    status: snapshot.status,
    unreadEmailCount: snapshot.pending_customer_emails.length,
    lastUpdatedAt: snapshot.updated_at ?? new Date().toISOString(),
    processingState,
    summary: snapshot.summary ?? "",
    issues: snapshot.issues.map((issue) => issue.description),
    messages: toChatMessages(snapshot),
    pendingEmail: toPendingEmail(snapshot.pending_customer_emails[0]),
    missingDocs: [...snapshot.missing_docs],
    availableFiles: [...(snapshot.available_files ?? [])]
  };
}

function setProcessingState(
  detail: ClaimDetail,
  processingState: ProcessingState
): ClaimDetail {
  return {
    ...detail,
    processingState
  };
}

export async function getClaims(): Promise<ClaimSummary[]> {
  const snapshots = await requestJson<BackendClaimSnapshot[] | ClaimSummary[]>(
    "/claims",
    { method: "GET" }
  );

  if (snapshots.length === 0) {
    return [];
  }

  if ("claim_id" in snapshots[0]) {
    return (snapshots as BackendClaimSnapshot[]).map((snapshot) => normalizeClaim(snapshot));
  }

  return snapshots as ClaimSummary[];
}

export async function getClaim(claimId: string): Promise<ClaimDetail | null> {
  try {
    const snapshot = await requestJson<BackendClaimSnapshot | ClaimDetail | null>(
      `/claims/${claimId}`,
      { method: "GET" }
    );

    if (!snapshot) {
      return null;
    }

    return "claim_id" in snapshot ? normalizeClaim(snapshot) : snapshot;
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return null;
    }

    throw error;
  }
}

export async function activateClaim(claimId: string): Promise<ClaimDetail | null> {
  const response = await requestJson<BackendClaimSnapshot | ClaimDetail | null>(
    `/claims/${claimId}/activate`,
    { method: "POST" }
  );

  if (!response) {
    return null;
  }

  const normalized = "claim_id" in response ? normalizeClaim(response) : response;
  return setProcessingState(normalized, "ready");
}

export async function incorporateEmail(claimId: string): Promise<ClaimDetail | null> {
  const response = await requestJson<BackendClaimSnapshot | ClaimDetail | null>(
    `/claims/${claimId}/incorporate-email`,
    { method: "POST" }
  );

  if (!response) {
    return null;
  }

  return "claim_id" in response ? normalizeClaim(response) : response;
}

export function getClaimFileUrl(claimId: string, fileName: string): string {
  return buildUrl(`/claims/${claimId}/files/${encodeURIComponent(fileName)}`);
}

export async function streamClaimMessage(
  claimId: string,
  content: string,
  onEvent: (event: ChatStreamEvent) => void
): Promise<void> {
  const response = await fetch(buildUrl(`/claims/${claimId}/messages`), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream"
    },
    body: JSON.stringify({ content })
  });

  if (!response.ok) {
    throw new Error(`Request failed with ${response.status}`);
  }

  await readEventStream(response, onEvent);
}
