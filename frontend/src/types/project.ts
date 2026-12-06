// Mirrors backend/schemas (contract v1). Change both sides together, see CONTRIBUTING.md.
export type BuildMode = 'quick' | 'deep'
export type RunLabel = 'live' | 'offline_demo'
export type TraceStatus = 'passed' | 'failing' | 'untested' | 'not_run'
export type SessionStatus = 'queued' | 'running' | 'completed' | 'failed' | 'cancelled'

export interface ProjectRequest { description: string; mode: BuildMode; language?: 'python' }
export interface ProjectSession { id: string; title: string; status: SessionStatus; run_label: RunLabel; favorite: boolean; created_at: string; updated_at: string; tokens_used: number; error?: string | null; stop_reason?: string | null; request: ProjectRequest }

export interface AcceptanceCriterion { id: string; text: string }
export interface UserStory { id: string; story: string; acceptance_criteria: AcceptanceCriterion[] }
export interface Requirements { summary: string; assumptions: string[]; stories: UserStory[] }
export interface FilePlan { path: string; purpose: string; stories: string[] }
export interface Design { components: string[]; files: FilePlan[]; interfaces: string[]; notes: string }
export interface SourceFile { path: string; content: string }
export interface CodeBundle { files: SourceFile[]; notes: string }
export interface TestCoverage { test: string; criteria: string[] }
export interface TestBundle extends CodeBundle { coverage: TestCoverage[] }
export interface TestResult { name: string; outcome: 'passed' | 'failed' | 'error' | 'skipped'; message?: string | null }
export interface TestRun { id: string; round: number; passed: number; failed: number; errors: number; ok: boolean; results: TestResult[]; output: string; python_version?: string | null; pytest_version?: string | null }
export interface Review { verdict: 'approve' | 'changes_requested'; comments: string[]; security_notes: string[] }
export interface CriterionTrace { criterion_id: string; story_id: string; text: string; tests: string[]; files: string[]; status: TraceStatus }
export interface StoryTrace { story_id: string; story: string; status: TraceStatus; criteria: CriterionTrace[] }
export interface AgentExecution { id: string; agent: string; task: string; status: 'running' | 'done' | 'failed'; started_at: string; finished_at?: string | null; tokens_in: number; tokens_out: number; attempts: number; note?: string | null; error?: string | null; input?: Record<string, unknown> | null; output?: Record<string, unknown> | null }

export interface GraphNode { id: string; kind: 'request' | 'agent' | 'story' | 'file' | 'test' | 'run' | 'review'; label: string; status?: string | null; data: Record<string, unknown> }
export interface GraphEdge { id: string; source: string; target: string; kind: string }
export interface ProjectGraph { nodes: GraphNode[]; edges: GraphEdge[] }
export interface ProjectEvent { schema_version: string; id: string; session_id: string; type: string; agent?: string | null; timestamp: string; status: string; entity_ids: string[]; payload: Record<string, unknown> }
