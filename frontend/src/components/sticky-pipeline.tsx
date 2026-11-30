import { useRef } from 'react';
import { motion, useScroll, useSpring, useTransform } from 'framer-motion';
import { PIPELINE_STEPS } from '@/lib/pipeline';

const SCROLL_SPRING = { stiffness: 70, damping: 28, mass: 0.8, restDelta: 0.0005 };

export function StickyPipelineScroll() {
  const containerRef = useRef<HTMLDivElement>(null);

  const { scrollYProgress } = useScroll({
    target: containerRef,
    offset: ['start start', 'end end'],
  });

  const smoothProgress = useSpring(scrollYProgress, SCROLL_SPRING);
  const lineHeight = useTransform(smoothProgress, [0, 1], ['0%', '100%']);

  return (
    <section ref={containerRef} className="relative h-[240vh]">
      <div className="sticky top-0 flex h-screen items-center px-5">
        <div className="mx-auto grid w-full max-w-[980px] items-start gap-12 md:grid-cols-[1fr_1fr] md:gap-20">
          <div className="pt-8 md:pt-0">
            <p className="section-eyebrow">Under the hood</p>
            <h2 className="mt-2 text-3xl font-semibold tracking-tight md:text-4xl">
              A pipeline, not a prompt.
            </h2>
            <p className="mt-4 max-w-sm text-base">
              Six deterministic stages, each building on the last.
            </p>

            <div className="relative mt-12">
              <div className="absolute bottom-2 left-[5px] top-2 w-px bg-border" aria-hidden />
              <motion.div
                className="absolute left-[5px] top-2 w-px origin-top bg-primary/70"
                style={{ height: lineHeight }}
                aria-hidden
              />

              <ol>
                {PIPELINE_STEPS.map((step, i) => (
                  <PipelineStepRow
                    key={step.id}
                    index={i}
                    label={step.label}
                    detail={step.detail}
                    progress={smoothProgress}
                  />
                ))}
              </ol>
            </div>
          </div>

          <div className="relative hidden min-h-[320px] md:block">
            {PIPELINE_STEPS.map((step, i) => (
              <PipelinePanel
                key={step.id}
                index={i}
                label={step.label}
                detail={step.detail}
                progress={smoothProgress}
              />
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}

function stepCenter(index: number) {
  const segment = 1 / PIPELINE_STEPS.length;
  return segment * index + segment / 2;
}

function smoothFalloff(distance: number, radius: number, floor = 0.38) {
  const t = Math.min(distance / radius, 1);
  const eased = 1 - t * t * (3 - 2 * t);
  return floor + (1 - floor) * eased;
}

function PipelineStepRow({
  index,
  label,
  detail,
  progress,
}: {
  index: number;
  label: string;
  detail: string;
  progress: ReturnType<typeof useSpring>;
}) {
  const segment = 1 / PIPELINE_STEPS.length;
  const radius = segment * 0.52;

  const opacity = useTransform(progress, (value) =>
    smoothFalloff(Math.abs(value - stepCenter(index)), radius),
  );

  const dotScale = useTransform(progress, (value) => {
    const t = Math.min(Math.abs(value - stepCenter(index)) / (segment * 0.38), 1);
    return 1 + (1 - t * t) * 0.35;
  });

  const dotColor = useTransform(progress, (value) => {
    const t = Math.min(Math.abs(value - stepCenter(index)) / (segment * 0.38), 1);
    const alpha = 0.35 + (1 - t) * 0.65;
    return `rgba(0, 113, 227, ${alpha})`;
  });

  const labelColor = useTransform(progress, (value) => {
    const t = Math.min(Math.abs(value - stepCenter(index)) / (segment * 0.38), 1);
    return t < 0.5 ? '#f5f5f7' : '#86868b';
  });

  return (
    <motion.li style={{ opacity }} className="relative flex gap-5 py-4">
      <motion.span
        className="relative z-10 mt-2 h-2.5 w-2.5 shrink-0 rounded-full"
        style={{ scale: dotScale, backgroundColor: dotColor }}
        aria-hidden
      />
      <div>
        <motion.p className="font-medium" style={{ color: labelColor }}>
          {label}
        </motion.p>
        <p className="mt-0.5 text-sm leading-relaxed text-muted-foreground">{detail}</p>
      </div>
    </motion.li>
  );
}

function PipelinePanel({
  index,
  label,
  detail,
  progress,
}: {
  index: number;
  label: string;
  detail: string;
  progress: ReturnType<typeof useSpring>;
}) {
  const segment = 1 / PIPELINE_STEPS.length;
  const radius = segment * 0.58;

  const opacity = useTransform(progress, (value) => {
    const distance = Math.abs(value - stepCenter(index));
    if (distance > radius) return 0;
    const t = distance / radius;
    return 1 - t * t;
  });

  const y = useTransform(progress, (value) => (value - stepCenter(index)) * -20);

  const scale = useTransform(progress, (value) => {
    const distance = Math.abs(value - stepCenter(index));
    if (distance > radius) return 0.97;
    const t = distance / radius;
    return 1 - t * 0.03;
  });

  return (
    <motion.div
      className="absolute inset-0 flex items-center"
      style={{ opacity, y, scale }}
    >
      <div className="w-full rounded-2xl border border-border bg-[#1d1d1f] p-8">
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary">{label}</p>
        <p className="mt-4 text-lg font-medium text-foreground">{detail}</p>
        <div className="mt-8 space-y-2">
          <div className="h-px w-full bg-border" />
          <div className="h-px w-4/5 bg-border/70" />
          <div className="h-px w-3/5 bg-primary/40" />
        </div>
      </div>
    </motion.div>
  );
}
