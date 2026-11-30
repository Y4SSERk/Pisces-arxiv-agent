import type { ReactNode } from 'react';

export function OceanBackground() {
  return null;
}

export function WaveDivider() {
  return <div className="mx-auto max-w-[980px] border-t border-border" aria-hidden />;
}

export function PiscesLogo({ size = 'md' }: { size?: 'sm' | 'md' | 'lg' }) {
  const sizes = { sm: 'text-sm', md: 'text-base', lg: 'text-lg' };
  return (
    <span className={`${sizes[size]} font-semibold tracking-tight text-foreground`}>Pisces</span>
  );
}

export function MaterialAppBar({
  title,
  subtitle,
  left,
  right,
}: {
  title: string;
  subtitle?: ReactNode;
  left?: ReactNode;
  right?: ReactNode;
}) {
  return (
    <header className="site-nav sticky top-0 z-30">
      <div className="mx-auto flex max-w-3xl items-center justify-between gap-4 px-5 py-3 sm:px-6">
        <div className="flex min-w-0 items-center gap-4">
          {left}
          {(title || subtitle) && (
            <div className="min-w-0">
              {title && (
                <h1 className="truncate text-sm font-semibold text-foreground">{title}</h1>
              )}
              {subtitle && (
                <p className="truncate text-xs text-muted-foreground">{subtitle}</p>
              )}
            </div>
          )}
        </div>
        {right && <div className="flex shrink-0 items-center gap-1">{right}</div>}
      </div>
    </header>
  );
}
