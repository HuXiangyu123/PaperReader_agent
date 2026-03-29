export interface TaskEvent {
  type: 'node_start' | 'node_end' | 'status_change' | 'done';
  node?: string;
  status?: string;
  timestamp?: string;
  tokens_delta?: number;
  warnings?: string[];
}

export interface Task {
  task_id: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  created_at: string;
  completed_at?: string;
  result_markdown?: string;
  error?: string;
}

export const GRAPH_NODES = [
  'input_parse',
  'ingest_source',
  'extract_document_text',
  'normalize_metadata',
  'retrieve_evidence',
  'draft_report',
  'repair_report',
  'resolve_citations',
  'verify_claims',
  'apply_policy',
  'format_output',
] as const;

export type NodeName = typeof GRAPH_NODES[number];

export type NodeStatus = 'pending' | 'running' | 'done' | 'failed' | 'skipped';
