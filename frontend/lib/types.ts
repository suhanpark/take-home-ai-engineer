export type ClaimStatus =
  | "processing"
  | "complete"
  | "incomplete"
  | "needs_review"
  | (string & {});

export type ProcessingState = "idle" | "activating" | "ready" | (string & {});

export type ChatRole = "user" | "assistant" | "system";

export interface ClaimSummary {
  id: string;
  claimantName: string;
  vehicleLabel: string;
  lossDate: string;
  status: ClaimStatus;
  unreadEmailCount: number;
  lastUpdatedAt: string;
}

export interface ClaimMessage {
  id: string;
  role: ChatRole;
  content: string;
  createdAt: string;
  pending?: boolean;
}

export interface ClaimEmail {
  id: string;
  subject: string;
  from: string;
  receivedAt: string | null;
  preview: string;
  body: string;
  processedAt?: string | null;
}

export interface ClaimDetail extends ClaimSummary {
  processingState: ProcessingState;
  summary: string;
  issues: string[];
  messages: ClaimMessage[];
  pendingEmail: ClaimEmail | null;
  missingDocs: string[];
  availableFiles: ClaimFile[];
}

export interface ToolCallEvent {
  id?: string;
  name: string;
  status: "start" | "end";
  detail?: string;
}

export type ChatStreamEvent =
  | { type: "token"; token: string }
  | { type: "message"; message: ClaimMessage }
  | { type: "tool_call"; toolCall: ToolCallEvent }
  | { type: "done" }
  | { type: "error"; error: string };

export interface BackendClaimIssue {
  type: string;
  field: string;
  description: string;
  details: string;
}

export interface BackendClaimEmail {
  id: string | number;
  filename: string;
  sender: string | null;
  subject: string | null;
  body: string;
  body_preview: string;
  processed_at: string | null;
}

export interface BackendClaimField {
  value: string;
  normalized_value?: string | null;
  confidence: string;
  reason?: string | null;
  validation_ok?: boolean | null;
  validation_reason?: string | null;
  winner_reasoning?: string | null;
}

export interface BackendClaimDocument {
  id: number;
  filename: string;
  doc_type: string;
  version_status: string;
  is_duplicate: boolean;
}

export interface ClaimFile {
  name: string;
  path: string;
  kind: string;
}

export interface BackendChatMessage {
  id: string;
  role: ChatRole;
  content: string;
  created_at: string;
}

export interface BackendClaimSnapshot {
  claim_id: string;
  claimant_name: string | null;
  status: ClaimStatus;
  summary: string | null;
  updated_at?: string | null;
  issues: BackendClaimIssue[];
  missing_docs: string[];
  documents: BackendClaimDocument[];
  pending_customer_emails: BackendClaimEmail[];
  messages: BackendChatMessage[];
  extracted_fields: Record<string, BackendClaimField>;
  available_files?: ClaimFile[];
}
