export type WorkspacePhase =
  | 'idle'
  | 'search'
  | 'clean'
  | 'embed'
  | 'cluster'
  | 'synthesize'
  | 'grounding'
  | 'complete';

export const PIPELINE_STEPS = [
  { id: 'search', label: 'Search', detail: 'Query ArXiv for relevant papers' },
  { id: 'clean', label: 'Clean', detail: 'LaTeX normalization and metric preservation' },
  { id: 'embed', label: 'Embed', detail: 'Generate semantic embeddings' },
  { id: 'cluster', label: 'Cluster', detail: 'Hybrid TF-IDF + Cosine grouping' },
  { id: 'synthesize', label: 'Synthesize', detail: 'Grounded literature review generation' },
  { id: 'grounding', label: 'Evaluate', detail: 'LLM-as-a-judge hallucination check' },
] as const;

const ACTIVE_PHASES: WorkspacePhase[] = [
  'search',
  'clean',
  'embed',
  'cluster',
  'synthesize',
  'grounding',
];

export function getWorkspacePhase(isLoading: boolean, messageCount: number): WorkspacePhase {
  if (!isLoading && messageCount === 0) return 'idle';
  if (!isLoading && messageCount > 0) return 'complete';
  if (isLoading && messageCount > 0) return 'synthesize';
  return 'search';
}

export function getPipelineStepStatuses(
  phase: WorkspacePhase,
): ('pending' | 'active' | 'done')[] {
  if (phase === 'idle') return ACTIVE_PHASES.map(() => 'pending');
  if (phase === 'complete') return ACTIVE_PHASES.map(() => 'done');

  const idx = ACTIVE_PHASES.indexOf(phase as (typeof ACTIVE_PHASES)[number]);
  if (idx === -1) return ACTIVE_PHASES.map((_, i) => (i === 0 ? 'active' : 'pending'));

  return ACTIVE_PHASES.map((_, i) => {
    if (i < idx) return 'done';
    if (i === idx) return 'active';
    return 'pending';
  });
}

export function getProgressValue(phase: WorkspacePhase): number {
  if (phase === 'idle') return 0;
  if (phase === 'complete') return 100;

  const idx = ACTIVE_PHASES.indexOf(phase as (typeof ACTIVE_PHASES)[number]);
  if (idx === -1) return 10;
  return Math.round(((idx + 1) / ACTIVE_PHASES.length) * 90);
}

export function getPhaseLabel(phase: WorkspacePhase): string {
  switch (phase) {
    case 'idle':
      return 'Ready';
    case 'complete':
      return 'Complete';
    default:
      return PIPELINE_STEPS.find((s) => s.id === phase)?.label ?? 'Processing';
  }
}
