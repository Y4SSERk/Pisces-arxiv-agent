import { Braces, Download, FileText } from 'lucide-react';
import { Button } from '@/components/ui/button';
import {
  exportReviewJson,
  exportReviewMarkdown,
  exportReviewPdf,
} from '@/lib/export-review';

interface ExportMenuProps {
  query: string;
  messages: string[];
  disabled?: boolean;
}

export function ExportMenu({ query, messages, disabled = false }: ExportMenuProps) {
  const hasContent = messages.join('').trim().length > 0;

  if (!hasContent) return null;

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-accent/30 px-4 py-3">
      <div>
        <p className="text-sm font-medium text-foreground">Export review</p>
        <p className="text-xs text-muted-foreground">Download the pipeline output</p>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button
          variant="secondary"
          size="sm"
          disabled={disabled}
          onClick={() => exportReviewMarkdown(query, messages)}
          className="rounded-lg border border-border bg-background px-3"
        >
          <FileText className="h-3.5 w-3.5" />
          MD
        </Button>
        <Button
          variant="secondary"
          size="sm"
          disabled={disabled}
          onClick={() => exportReviewJson(query, messages)}
          className="rounded-lg border border-border bg-background px-3"
        >
          <Braces className="h-3.5 w-3.5" />
          JSON
        </Button>
        <Button
          variant="secondary"
          size="sm"
          disabled={disabled}
          onClick={() => void exportReviewPdf(query, messages)}
          className="rounded-lg border border-border bg-background px-3"
        >
          <Download className="h-3.5 w-3.5" />
          PDF
        </Button>
      </div>
    </div>
  );
}
