// Mirrors backend/schemas (contract v1). Change both sides together, see CONTRIBUTING.md.
export type ResearchMode = 'quick' | 'deep'
export type RunLabel = 'live' | 'offline_demo'
export type ClaimStatus = 'supported' | 'conflicting' | 'insufficient_evidence' | 'unverified'

export interface ResearchRequest { question: string; mode: ResearchMode; branches: number; source_types?: string[]; year_from?: number | null }
export interface ResearchSession { id: string; title: string; status: 'queued' | 'running' | 'completed' | 'failed' | 'cancelled'; run_label: RunLabel; favorite: boolean; created_at: string; updated_at: string; tokens_used: number; error?: string | null; request: ResearchRequest }
export interface Source { id: string; title: string; authors: string[]; year?: number; url: string; doi?: string | null; arxiv_id?: string | null; access: 'metadata' | 'abstract' | 'full_text'; subquestion_ids: string[] }
export interface Evidence { id: string; source_id: string; subquestion_id: string; text: string; kind: 'ai_summary_of_abstract' | 'direct_quote_full_text' }
export interface Claim { id: string; text: string; subquestion_id: string; evidence_for: string[]; evidence_against: string[]; status: ClaimStatus }
export interface ReportSection { id: string; title: string; body_markdown: string; citations: string[] }
export interface ResearchReport { title: string; sections: ReportSection[]; references: string[]; invalid_citations: string[] }
export interface GraphNode { id: string; kind: 'question' | 'subquestion' | 'agent' | 'source' | 'evidence' | 'claim' | 'insight' | 'report'; label: string; status?: string | null; data: Record<string, unknown> }
export interface GraphEdge { id: string; source: string; target: string; kind: string }
export interface ResearchGraph { nodes: GraphNode[]; edges: GraphEdge[] }
export interface ResearchEvent { schema_version: string; id: string; session_id: string; type: string; agent?: string | null; timestamp: string; status: string; entity_ids: string[]; payload: Record<string, unknown> }
