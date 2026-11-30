import type { FormEvent, RefObject } from 'react';
import { motion } from 'framer-motion';
import { ArrowLeft, ArrowRight, Trash2 } from 'lucide-react';
import { ExportMenu } from '@/components/export-menu';
import { MaterialAppBar, PiscesLogo } from '@/components/ocean-ui';
import { PipelineProgress } from '@/components/pipeline-progress';
import { ResearchOutput } from '@/components/research-output';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Skeleton } from '@/components/ui/skeleton';
import { getPhaseLabel, getWorkspacePhase } from '@/lib/pipeline';

interface WorkspaceProps {
  query: string;
  messages: string[];
  isLoading: boolean;
  messagesEndRef: RefObject<HTMLDivElement | null>;
  onQueryChange: (value: string) => void;
  onSubmit: (e: FormEvent) => void;
  onClear: () => void;
  onBackHome: () => void;
}

const EXAMPLES = [
  'Prompt engineering for large language models',
  'Diffusion models for image generation',
  'Protein folding with deep learning',
];

export function Workspace({
  query,
  messages,
  isLoading,
  messagesEndRef,
  onQueryChange,
  onSubmit,
  onClear,
  onBackHome,
}: WorkspaceProps) {
  const phase = getWorkspacePhase(isLoading, messages.length);
  const isEmpty = messages.length === 0 && !isLoading;

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.25 }}
      className="flex h-screen flex-col bg-background"
    >
      <MaterialAppBar
        title="Workspace"
        left={<PiscesLogo size="sm" />}
        right={
          <>
            {(isLoading || messages.length > 0) && (
              <span className="hidden text-xs text-muted-foreground sm:inline">
                {getPhaseLabel(phase)}
              </span>
            )}
            <Button variant="ghost" size="sm" onClick={onClear} disabled={messages.length === 0 && !isLoading}>
              <Trash2 className="h-4 w-4" />
            </Button>
            <Button variant="ghost" size="sm" onClick={onBackHome}>
              <ArrowLeft className="h-4 w-4" />
              <span className="hidden sm:inline">Home</span>
            </Button>
          </>
        }
      />

      <ScrollArea className="flex-1">
        <div className="mx-auto max-w-3xl space-y-8 px-5 py-10 sm:px-6">
          {(isLoading || phase !== 'idle') && (
            <PipelineProgress phase={phase} compact={messages.length > 0} />
          )}

          {isEmpty && (
            <div className="py-16 text-center sm:py-24">
              <h2 className="text-2xl font-semibold tracking-tight md:text-3xl">
                What are you researching?
              </h2>
              <p className="mx-auto mt-3 max-w-md text-[15px] text-muted-foreground">
                One question in. A structured, cited literature review out, built from real ArXiv
                papers, not model memory.
              </p>
              <div className="mx-auto mt-12 max-w-md space-y-2 text-left">
                {EXAMPLES.map((example) => (
                  <button
                    key={example}
                    type="button"
                    onClick={() => onQueryChange(example)}
                    className="block w-full rounded-lg border border-border px-4 py-3 text-left text-[15px] text-muted-foreground transition-colors hover:border-muted-foreground/30 hover:text-foreground"
                  >
                    {example}
                  </button>
                ))}
              </div>
            </div>
          )}

          {isLoading && messages.length === 0 && (
            <div className="space-y-3 py-4">
              <Skeleton className="h-4 w-3/4 bg-accent" />
              <Skeleton className="h-4 w-full bg-accent" />
              <Skeleton className="h-4 w-5/6 bg-accent" />
              <Skeleton className="mt-6 h-32 w-full bg-accent" />
            </div>
          )}

          <ExportMenu query={query} messages={messages} disabled={isLoading} />

          <ResearchOutput messages={messages} isStreaming={isLoading && messages.length > 0} />

          <div ref={messagesEndRef} />
        </div>
      </ScrollArea>

      <div className="border-t border-border px-5 py-4 sm:px-6">
        <form onSubmit={onSubmit} className="mx-auto flex max-w-3xl items-center gap-3">
          <Input
            placeholder="Research topic"
            value={query}
            onChange={(e) => onQueryChange(e.target.value)}
            disabled={isLoading}
            className="h-11 flex-1 rounded-full border-0 bg-accent px-5 text-[15px]"
          />
          <Button
            type="submit"
            size="icon"
            disabled={isLoading || !query.trim()}
            aria-label="Start research"
            className="h-11 w-11 shrink-0 p-0 bg-primary text-primary-foreground shadow-sm transition-transform hover:bg-[#0077ED] hover:scale-[1.02] active:scale-[0.98] disabled:opacity-40 disabled:hover:scale-100"
          >
            <ArrowRight className="!h-5 !w-5 shrink-0 stroke-[2.5] text-primary-foreground" aria-hidden />
          </Button>
        </form>
      </div>
    </motion.div>
  );
}
