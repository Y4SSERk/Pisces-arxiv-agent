import { motion } from 'framer-motion';
import { Check, Loader2 } from 'lucide-react';
import { Progress } from '@/components/ui/progress';
import {
  PIPELINE_STEPS,
  getPhaseLabel,
  getPipelineStepStatuses,
  getProgressValue,
  type WorkspacePhase,
} from '@/lib/pipeline';
import { cn } from '@/lib/utils';

interface PipelineProgressProps {
  phase: WorkspacePhase;
  compact?: boolean;
}

export function PipelineProgress({ phase, compact = false }: PipelineProgressProps) {
  const statuses = getPipelineStepStatuses(phase);
  const progress = getProgressValue(phase);
  const activeStep = PIPELINE_STEPS.find((_, i) => statuses[i] === 'active');

  if (compact) {
    return (
      <div className="space-y-2">
        <div className="flex items-center justify-between text-xs text-muted-foreground">
          <span>{activeStep?.label ?? getPhaseLabel(phase)}</span>
          <span className="tabular-nums">{progress}%</span>
        </div>
        <Progress value={progress} className="h-0.5" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <p className="text-sm font-medium text-foreground">{getPhaseLabel(phase)}</p>
        <Progress value={progress} className="mt-3 h-0.5" />
      </div>
      <ol className="space-y-3">
        {PIPELINE_STEPS.map((step, i) => (
          <motion.li
            key={step.id}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.2, delay: i * 0.03 }}
            className={cn(
              'flex items-center gap-3 text-sm',
              statuses[i] === 'pending' && 'text-muted-foreground',
              statuses[i] === 'active' && 'text-foreground',
              statuses[i] === 'done' && 'text-muted-foreground',
            )}
          >
            <span className="flex h-4 w-4 shrink-0 items-center justify-center">
              {statuses[i] === 'done' ? (
                <Check className="h-3.5 w-3.5 text-primary" strokeWidth={2} />
              ) : statuses[i] === 'active' ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin text-primary" />
              ) : (
                <span className="h-1.5 w-1.5 rounded-full bg-muted-foreground/30" />
              )}
            </span>
            {step.label}
          </motion.li>
        ))}
      </ol>
    </div>
  );
}
