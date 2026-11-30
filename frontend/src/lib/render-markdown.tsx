import type { ReactNode } from 'react';

const CITATION_PATTERN = /(\[[^\]]+\])/g;
const ARXIV_PATTERN = /(arXiv:\s*\d{4}\.\d{4,5}(?:v\d+)?)/gi;
const URL_PATTERN = /(https?:\/\/[^\s<>\])",]+)/g;
const MD_LINK_PATTERN = /\[([^\]]+)\]\(([^)]+)\)/g;
const ARXIV_ID = /^\d{4}\.\d{4,5}(v\d+)?$/;
const BOLD_PATTERN = /\*\*([^*]+)\*\*/g;
const ITALIC_PATTERN = /(?<!\*)\*([^*]+)\*(?!\*)/g;

const LABEL_KEYS = new Set([
  'theme title',
  'evidence density',
  'core idea',
  'grouping rationale & scope',
  'grouping rationale',
  'key methodological pattern',
  'constraint sharpness',
  'gap title',
  'evidence anchor',
  'unresolved cause',
  'unresolved limiting cause',
  'real-world consequence',
  'structural insight',
  'explicit trade-off statement',
  'inter-theme interaction',
  'agreement & tension',
]);

function isCitationToken(part: string) {
  return part.startsWith('[') && part.endsWith(']');
}

type TokenMatch = { index: number; length: number; node: ReactNode };

function findEarliestToken(text: string, keyPrefix: string, partIndexRef: { current: number }): TokenMatch | null {
  const candidates: TokenMatch[] = [];

  for (const match of text.matchAll(MD_LINK_PATTERN)) {
    if (match.index === undefined) continue;
    const idx = partIndexRef.current++;
    candidates.push({
      index: match.index,
      length: match[0].length,
      node: (
        <a
          key={`${keyPrefix}-md-${idx}`}
          href={match[2]}
          target="_blank"
          rel="noopener noreferrer"
          className={ARXIV_ID.test(match[1]) ? 'research-citation' : 'research-link'}
        >
          {match[1]}
        </a>
      ),
    });
  }

  for (const match of text.matchAll(URL_PATTERN)) {
    if (match.index === undefined) continue;
    const idx = partIndexRef.current++;
    candidates.push({
      index: match.index,
      length: match[0].length,
      node: (
        <a
          key={`${keyPrefix}-url-${idx}`}
          href={match[1]}
          target="_blank"
          rel="noopener noreferrer"
          className="research-link"
        >
          {match[1]}
        </a>
      ),
    });
  }

  ARXIV_PATTERN.lastIndex = 0;
  for (const match of text.matchAll(ARXIV_PATTERN)) {
    if (match.index === undefined) continue;
    const idx = partIndexRef.current++;
    candidates.push({
      index: match.index,
      length: match[0].length,
      node: (
        <a
          key={`${keyPrefix}-arx-${idx}`}
          href={arxivHref(match[1])}
          target="_blank"
          rel="noopener noreferrer"
          className="research-link"
        >
          {match[1].replace(/\s+/g, '')}
        </a>
      ),
    });
  }

  for (const match of text.matchAll(CITATION_PATTERN)) {
    if (match.index === undefined || !isCitationToken(match[1])) continue;
    const idx = partIndexRef.current++;
    candidates.push({
      index: match.index,
      length: match[0].length,
      node: (
        <span key={`${keyPrefix}-cite-${idx}`} className="research-citation">
          {match[1]}
        </span>
      ),
    });
  }

  if (candidates.length === 0) return null;
  return candidates.reduce((best, candidate) => (candidate.index < best.index ? candidate : best));
}

function arxivHref(match: string): string {
  const id = match.replace(/^arXiv:\s*/i, '').trim();
  return `https://arxiv.org/abs/${id}`;
}

function isPlaceholderLabel(label: string): boolean {
  const normalized = label.toLowerCase().trim();
  return LABEL_KEYS.has(normalized) || /^(theme|gap)\s+\d+$/.test(normalized);
}

function parseBoldAsLabel(text: string): { label: string; value: string } | null {
  const match = text.match(/^\*\*([^*]+)\*\*\s*:?\s*(.*)$/s);
  if (!match) return null;
  const label = match[1].trim();
  const value = match[2].trim();
  if (isPlaceholderLabel(label) && !value) return null;
  return { label, value };
}

function parseFieldLine(text: string): { label: string; value: string } | null {
  const bold = parseBoldAsLabel(text);
  if (bold?.value) return bold;

  const plain = text.match(/^([^:*\n][^:\n]{0,60}):\s*(.+)$/s);
  if (plain) {
    const label = plain[1].trim();
    const value = plain[2].trim();
    if (label && value && !label.startsWith('http')) {
      return { label, value };
    }
  }
  return null;
}

function renderInlineSegment(text: string, keyPrefix: string): ReactNode[] {
  if (!text) return [];

  const nodes: ReactNode[] = [];
  let remaining = text;
  const partIndexRef = { current: 0 };

  while (remaining.length > 0) {
    const token = findEarliestToken(remaining, keyPrefix, partIndexRef);
    if (!token) break;

    if (token.index > 0) {
      nodes.push(...renderStyledText(remaining.slice(0, token.index), `${keyPrefix}-pre${nodes.length}`));
    }
    nodes.push(token.node);
    remaining = remaining.slice(token.index + token.length);
  }

  if (remaining) {
    nodes.push(...renderStyledText(remaining, `${keyPrefix}-styled${nodes.length}`));
  }

  return nodes;
}

function renderStyledText(text: string, keyPrefix: string, startIndex = 0): ReactNode[] {
  const parts: ReactNode[] = [];
  let remaining = text;
  let i = startIndex;

  while (remaining.length > 0) {
    BOLD_PATTERN.lastIndex = 0;
    ITALIC_PATTERN.lastIndex = 0;
    const bold = BOLD_PATTERN.exec(remaining);
    const italic = ITALIC_PATTERN.exec(remaining);

    const boldIndex = bold?.index ?? Number.POSITIVE_INFINITY;
    const italicIndex = italic?.index ?? Number.POSITIVE_INFINITY;

    if (boldIndex === Number.POSITIVE_INFINITY && italicIndex === Number.POSITIVE_INFINITY) {
      parts.push(<span key={`${keyPrefix}-plain-${i}`}>{remaining}</span>);
      break;
    }

    if (boldIndex <= italicIndex && bold) {
      if (boldIndex > 0) {
        parts.push(<span key={`${keyPrefix}-plain-${i++}`}>{remaining.slice(0, boldIndex)}</span>);
      }
      parts.push(<strong key={`${keyPrefix}-b-${i++}`}>{bold[1]}</strong>);
      remaining = remaining.slice(boldIndex + bold[0].length);
      continue;
    }

    if (italic) {
      if (italicIndex > 0) {
        parts.push(<span key={`${keyPrefix}-plain-${i++}`}>{remaining.slice(0, italicIndex)}</span>);
      }
      parts.push(<em key={`${keyPrefix}-i-${i++}`}>{italic[1]}</em>);
      remaining = remaining.slice(italicIndex + italic[0].length);
    }
  }

  return parts;
}

export function InlineMarkdown({ text }: { text: string }) {
  return <>{renderInlineSegment(text, 'inline')}</>;
}

function renderListItems(items: string[], ordered: boolean) {
  const Tag = ordered ? 'ol' : 'ul';
  return (
    <Tag>
      {items.map((item, j) => {
        const content = item;
        const asLabel = parseFieldLine(content);
        if (asLabel?.value) {
          return (
            <li key={j}>
              <span className="research-field-label inline">{asLabel.label}: </span>
              <span className="research-field-value inline">
                <InlineMarkdown text={asLabel.value} />
              </span>
            </li>
          );
        }
        return (
          <li key={j}>
            <InlineMarkdown text={content} />
          </li>
        );
      })}
    </Tag>
  );
}

/** Fix LLM citation quirks: [[id]](url) → [id](url), [[id]] → [id]. */
function normalizeCitations(body: string): string {
  return body
    .replace(/\[\[([^\]]+)\]\]\s*\(/g, '[$1](')
    .replace(/\[\[([^\]]+)\]\]/g, '[$1]')
    .replace(/\[([^\]]+)\]\s+\((https?:\/\/[^)]+)\)/g, '[$1]($2)')
    // LLMs often inline several bullets / labels on one line — split them out
    .replace(/[ \t]+[*•-][ \t]+(?=\*\*)/g, '\n* ')
    .replace(/([.!?)\]])[ \t]+(\*\*[A-Z][^*\n]{1,40}(?::\*\*|\*\*:))/g, '$1\n$2')
    .replace(/([.!?)\]])[ \t]+\*[ \t]+(?=[A-Z][^:\n]{1,40}:)/g, '$1\n* ');
}

type Block =
  | { type: 'h2' | 'h3' | 'p'; text: string }
  | { type: 'hr' }
  | { type: 'field'; label: string; value: string }
  | { type: 'list'; ordered: boolean; items: string[] };

const LIST_RE = /^\s*([-*•]|\d+\.)\s+/;

function toBlocks(body: string): Block[] {
  const blocks: Block[] = [];
  let para: string[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;

  const flushPara = () => {
    if (para.length) blocks.push({ type: 'p', text: para.join(' ') });
    para = [];
  };
  const flushList = () => {
    if (list) blocks.push({ type: 'list', ...list });
    list = null;
  };

  for (const raw of normalizeCitations(body).split('\n')) {
    const line = raw.trim();
    if (!line) { flushPara(); flushList(); continue; }

    if (/^---+$/.test(line)) { flushPara(); flushList(); blocks.push({ type: 'hr' }); continue; }
    const h = line.match(/^(#{2,4})\s+(.*)$/);
    if (h) { flushPara(); flushList(); blocks.push({ type: h[1].length === 2 ? 'h2' : 'h3', text: h[2] }); continue; }

    const li = line.match(LIST_RE);
    if (li) {
      flushPara();
      const ordered = /\d/.test(li[1]);
      if (!list || list.ordered !== ordered) { flushList(); list = { ordered, items: [] }; }
      list.items.push(line.replace(LIST_RE, ''));
      continue;
    }

    // "**Label:** value" or "Label: value" on its own line → field
    const field = /^\*\*|^\*[^*]/.test(line) || !para.length ? parseFieldLine(line.replace(/^\*([^*:]+):\*\s*/, '**$1**: ')) : null;
    if (field?.value) { flushPara(); flushList(); blocks.push({ type: 'field', ...field }); continue; }

    // A standalone bold line acts as a sub-heading
    const boldOnly = line.match(/^\*\*([^*]+)\*\*:?$/);
    if (boldOnly) { flushPara(); flushList(); blocks.push({ type: 'h3', text: boldOnly[1] }); continue; }

    if (list) {
      // continuation of the previous list item
      const items = (list as { items: string[] }).items;
      items[items.length - 1] += ' ' + line;
      continue;
    }
    para.push(line);
  }
  flushPara();
  flushList();
  return blocks;
}

export function MarkdownBlock({ body }: { body: string }) {
  const blocks = toBlocks(body);

  return (
    <div className="prose-research">
      {blocks.map((b, i) => {
        switch (b.type) {
          case 'hr':
            return <hr key={i} />;
          case 'h2':
            return <h2 key={i}><InlineMarkdown text={b.text} /></h2>;
          case 'h3':
            return <h3 key={i}><InlineMarkdown text={b.text} /></h3>;
          case 'field':
            return (
              <div key={i} className="research-field">
                <div className="research-field-label">{b.label}</div>
                <div className="research-field-value"><InlineMarkdown text={b.value} /></div>
              </div>
            );
          case 'list':
            return <div key={i}>{renderListItems(b.items, b.ordered)}</div>;
          default:
            return <p key={i}><InlineMarkdown text={b.text} /></p>;
        }
      })}
    </div>
  );
}
