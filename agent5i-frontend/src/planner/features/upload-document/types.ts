export type UploadDocStatus = 'queued' | 'parsing' | 'parsed' | 'failed';

export type UploadSessionStatus =
  | 'pending'
  | 'parsing'
  | 'ready_to_synthesize'
  | 'synthesized'
  | 'failed';

export interface UploadedDocumentRead {
  id: string;
  filename: string;
  doc_type: string;
  mime_type: string | null;
  size_bytes: number;
  status: UploadDocStatus;
  parse_error: string | null;
  summary: string | null;
  created_at: string | null;
  parsed_at: string | null;
}

export interface UploadSessionRead {
  id: string;
  status: UploadSessionStatus;
  domain: string | null;
  conversation_id: string | null;
  error: string | null;
  documents: UploadedDocumentRead[];
  created_at: string | null;
  updated_at: string | null;
  synthesized_at: string | null;
}

export interface SynthesizeResponse {
  session_id: string;
  conversation_id: string;
  blueprint_node_count: number;
  blueprint_edge_count: number;
  clarifications_pending: number;
  first_clarification: string | null;
}
