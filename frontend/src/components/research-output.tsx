import { useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import { ChevronDown } from 'lucide-react';
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from '@/components/ui/collapsible';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { MarkdownBlock } from '@/lib/render-markdown';
import { parseResearchSections, type ResearchSection, type SectionKind } from '@/lib/research-sections';
import { cn } from '@/lib/utils';

function sectionPanelClass(kind: SectionKind) {
  switch (kind) {
    case 'conflict':
      return 'section-panel-conflict';
    case 'theme':
      return 'section-panel-theme';
    case 'gap':
      return 'section-panel-gap';
    default:
      return '';
  }
}

function sectionKindLabel(kind: SectionKind) {
  switch (kind) {
    case 'conflict':
      return 'Contradiction';
    case 'theme':
      return 'Theme';
    case 'gap':
      return 'Gap';
    case 'overview':
      return 'Overview';
    default:
      return null;
  }
}

interface ResearchOutputProps {
  messages: string[];
  isStreaming: boolean;
}

export function ResearchOutput({ messages, isStreaming }: ResearchOutputProps) {
  const fullText = messages.join('');
  const sections = useMemo(() => parseResearchSections(fullText), [fullText]);
  const [openSections, setOpenSections] = useState<Record<string, boolean>>({});

  const grouped = useMemo(() => {
    const overview = sections.filter((s) => s.kind === 'overview' || s.kind === 'default');
    const themes = sections.filter((s) => s.kind === 'theme');
    const conflicts = sections.filter((s) => s.kind === 'conflict');
    const gaps = sections.filter((s) => s.kind === 'gap');
    return { overview, themes, conflicts, gaps, all: sections };
  }, [sections]);

  if (!fullText) return null;

  const sectionKey = (section: ResearchSection, index: number) =>
    `${section.title}-${index}`;

  const renderSectionList = (list: ResearchSection[], prefix: string) => (
    <div className="divide-y divide-border overflow-hidden rounded-xl border border-border">
      {list.map((section, index) => {
        const key = sectionKey(section, index);
        const storageKey = `${prefix}-${key}`;
        const isOpen = openSections[storageKey] ?? index === 0;
        const kindLabel = sectionKindLabel(section.kind);

        return (
          <Collapsible
            key={storageKey}
            open={isOpen}
            onOpenChange={(open) =>
              setOpenSections((prev) => ({ ...prev, [storageKey]: open }))
            }
          >
            <CollapsibleTrigger
              className={cn(
                'flex w-full items-center justify-between gap-4 px-5 py-4 text-left transition-colors hover:bg-accent/40',
                sectionPanelClass(section.kind),
              )}
            >
              <div className="min-w-0">
                {kindLabel && (
                  <span className="mb-1 block text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
                    {kindLabel}
                  </span>
                )}
                <span className="text-base font-medium leading-snug text-foreground">
                  {section.title.replace(/^\d+\.\s*/, '')}
                </span>
              </div>
              <ChevronDown
                className={cn(
                  'h-4 w-4 shrink-0 text-muted-foreground transition-transform duration-200',
                  isOpen && 'rotate-180',
                )}
              />
            </CollapsibleTrigger>
            <CollapsibleContent>
              <div className="border-t border-border bg-black/20 px-6 py-6 sm:px-8">
                <MarkdownBlock body={section.body} />
              </div>
            </CollapsibleContent>
          </Collapsible>
        );
      })}
    </div>
  );

  if (sections.length <= 1) {
    return (
      <motion.article
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.25 }}
        className="reading-column rounded-xl border border-border bg-black/20 px-6 py-8 sm:px-8"
      >
        <MarkdownBlock body={fullText} />
        {isStreaming && (
          <p className="mt-8 flex items-center gap-2 text-xs text-muted-foreground">
            <span className="inline-block h-1.5 w-1.5 animate-pulse rounded-full bg-primary" />
            Writing your review…
          </p>
        )}
      </motion.article>
    );
  }

  const defaultTab =
    grouped.conflicts.length > 0
      ? 'conflicts'
      : grouped.themes.length > 0
        ? 'themes'
        : 'all';

  return (
    <div className="reading-column space-y-6">
      <Tabs defaultValue={defaultTab}>
        <TabsList className="scrollbar-none w-full justify-start overflow-x-auto">
          <TabsTrigger value="all">Full review</TabsTrigger>
          {grouped.overview.length > 0 && <TabsTrigger value="overview">Overview</TabsTrigger>}
          {grouped.themes.length > 0 && (
            <TabsTrigger value="themes">Themes ({grouped.themes.length})</TabsTrigger>
          )}
          {grouped.conflicts.length > 0 && (
            <TabsTrigger value="conflicts">Conflicts ({grouped.conflicts.length})</TabsTrigger>
          )}
          {grouped.gaps.length > 0 && (
            <TabsTrigger value="gaps">Gaps ({grouped.gaps.length})</TabsTrigger>
          )}
        </TabsList>

        <TabsContent value="all">{renderSectionList(grouped.all, 'all')}</TabsContent>
        <TabsContent value="overview">{renderSectionList(grouped.overview, 'overview')}</TabsContent>
        <TabsContent value="themes">{renderSectionList(grouped.themes, 'themes')}</TabsContent>
        <TabsContent value="conflicts">{renderSectionList(grouped.conflicts, 'conflicts')}</TabsContent>
        <TabsContent value="gaps">{renderSectionList(grouped.gaps, 'gaps')}</TabsContent>
      </Tabs>

      {isStreaming && (
        <p className="flex items-center gap-2 text-xs text-muted-foreground">
          <span className="inline-block h-1.5 w-1.5 animate-pulse rounded-full bg-primary" />
          Writing your review…
        </p>
      )}
    </div>
  );
}
