export type SectionKind = 'overview' | 'theme' | 'conflict' | 'gap' | 'grounding' | 'default';

export interface ResearchSection {
  title: string;
  body: string;
  kind: SectionKind;
}

function classifySection(title: string): SectionKind {
  const lower = title.toLowerCase();
  if (/conflict|contradiction|tension|disagree/.test(lower)) return 'conflict';
  if (/theme|thematic|cluster|group/.test(lower)) return 'theme';
  if (/gap|future|limitation|open question/.test(lower)) return 'gap';
  if (/overview|summary|introduction/.test(lower)) return 'overview';
  if (/grounding|warning|hallucination/.test(lower)) return 'grounding';
  return 'default';
}

export function parseResearchSections(text: string): ResearchSection[] {
  const trimmed = text.trim();
  if (!trimmed) return [];

  const chunks = trimmed.split(/\n(?=##\s)/);
  if (chunks.length === 1 && !chunks[0].startsWith('##')) {
    return [{ title: 'Research Output', body: trimmed, kind: 'default' }];
  }

  return chunks
    .map((chunk) => {
      const match = chunk.match(/^##\s+(.+?)(?:\n([\s\S]*))?$/);
      if (!match) return null;
      const title = match[1].trim();
      const body = (match[2] ?? '').trim();
      return { title, body, kind: classifySection(title) };
    })
    .filter((s): s is ResearchSection => s !== null && (s.body.length > 0 || s.title.length > 0));
}

export function getReviewText(messages: string[]): string {
  return messages.join('').trim();
}
