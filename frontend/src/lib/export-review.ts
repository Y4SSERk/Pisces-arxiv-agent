import { parseResearchSections, getReviewText, type ResearchSection } from '@/lib/research-sections';

function slugify(value: string): string {
  return value
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
    .slice(0, 48);
}

export function buildExportFilename(query: string, extension: string): string {
  const slug = slugify(query) || 'literature-review';
  const date = new Date().toISOString().slice(0, 10);
  return `pisces-${slug}-${date}.${extension}`;
}

export interface ReviewExportPayload {
  query: string;
  exportedAt: string;
  content: string;
  sections: ResearchSection[];
  messageCount: number;
}

export function buildReviewExportPayload(query: string, messages: string[]): ReviewExportPayload {
  const content = getReviewText(messages);
  return {
    query,
    exportedAt: new Date().toISOString(),
    content,
    sections: parseResearchSections(content),
    messageCount: messages.length,
  };
}

function downloadBlob(content: string, filename: string, mimeType: string) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

export function exportReviewMarkdown(query: string, messages: string[]) {
  const payload = buildReviewExportPayload(query, messages);
  const body = [
    '---',
    `query: "${payload.query.replace(/"/g, '\\"')}"`,
    `exported: ${payload.exportedAt}`,
    '---',
    '',
    payload.content,
  ].join('\n');

  downloadBlob(body, buildExportFilename(query, 'md'), 'text/markdown;charset=utf-8');
}

export function exportReviewJson(query: string, messages: string[]) {
  const payload = buildReviewExportPayload(query, messages);
  downloadBlob(
    JSON.stringify(payload, null, 2),
    buildExportFilename(query, 'json'),
    'application/json;charset=utf-8',
  );
}

export async function exportReviewPdf(query: string, messages: string[]) {
  const { jsPDF } = await import('jspdf');
  const payload = buildReviewExportPayload(query, messages);

  const doc = new jsPDF({ unit: 'pt', format: 'a4' });
  const margin = 52;
  const pageHeight = doc.internal.pageSize.getHeight();
  const pageWidth = doc.internal.pageSize.getWidth();
  const maxWidth = pageWidth - margin * 2;
  let y = margin;

  const ensureSpace = (height: number) => {
    if (y + height > pageHeight - margin) {
      doc.addPage();
      y = margin;
    }
  };

  doc.setFont('helvetica', 'bold');
  doc.setFontSize(16);
  doc.setTextColor(20, 20, 20);
  doc.text('Pisces Literature Review', margin, y);
  y += 22;

  doc.setFont('helvetica', 'normal');
  doc.setFontSize(10);
  doc.setTextColor(90, 90, 90);
  ensureSpace(16);
  doc.text(`Query: ${payload.query}`, margin, y);
  y += 14;
  doc.text(`Exported: ${new Date(payload.exportedAt).toLocaleString()}`, margin, y);
  y += 24;

  doc.setDrawColor(210, 210, 210);
  doc.line(margin, y, pageWidth - margin, y);
  y += 20;

  doc.setFont('helvetica', 'normal');
  doc.setFontSize(11);
  doc.setTextColor(30, 30, 30);

  const paragraphs = payload.content.split(/\n\n+/);
  for (const paragraph of paragraphs) {
    const trimmed = paragraph.trim();
    if (!trimmed) continue;

    const isHeading = trimmed.startsWith('## ');
    if (isHeading) {
      ensureSpace(24);
      doc.setFont('helvetica', 'bold');
      doc.setFontSize(13);
      const heading = trimmed.replace(/^##\s+/, '');
      const headingLines = doc.splitTextToSize(heading, maxWidth) as string[];
      for (const line of headingLines) {
        ensureSpace(18);
        doc.text(line, margin, y);
        y += 18;
      }
      y += 6;
      doc.setFont('helvetica', 'normal');
      doc.setFontSize(11);
      continue;
    }

    const lines = doc.splitTextToSize(trimmed.replace(/\n/g, ' '), maxWidth) as string[];
    for (const line of lines) {
      ensureSpace(15);
      doc.text(line, margin, y);
      y += 15;
    }
    y += 8;
  }

  doc.save(buildExportFilename(query, 'pdf'));
}
