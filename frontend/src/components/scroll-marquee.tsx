const ITEMS = [
  'ArXiv Search',
  'Semantic Clustering',
  'NLI Conflict Detection',
  'Inline Citations',
  'Grounded Synthesis',
  'Live Streaming',
];

export function ScrollMarquee() {
  const track = [...ITEMS, ...ITEMS];

  return (
    <div className="scroll-marquee relative border-y border-border py-4" aria-hidden>
      <div className="scroll-marquee-fade scroll-marquee-fade-left pointer-events-none absolute inset-y-0 left-0 z-10 w-20" />
      <div className="scroll-marquee-fade scroll-marquee-fade-right pointer-events-none absolute inset-y-0 right-0 z-10 w-20" />
      <div className="overflow-hidden">
        <div className="scroll-marquee-track flex w-max items-center gap-10">
          {track.map((item, i) => (
            <span
              key={`${item}-${i}`}
              className="flex shrink-0 items-center gap-10 text-xs font-medium uppercase tracking-[0.12em] text-muted-foreground/80"
            >
              {item}
              <span className="h-1 w-1 rounded-full bg-border" />
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
