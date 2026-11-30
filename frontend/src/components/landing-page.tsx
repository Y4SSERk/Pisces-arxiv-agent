import { useRef } from 'react';
import { motion, useScroll, useTransform } from 'framer-motion';
import { ChevronRight } from 'lucide-react';
import { HeroVisual } from '@/components/hero-visual';
import { MaterialAppBar, PiscesLogo, WaveDivider } from '@/components/ocean-ui';
import { ScrollMarquee } from '@/components/scroll-marquee';
import { ScrollReveal, ScrollRevealItem, ScrollRevealStagger } from '@/components/scroll-reveal';
import { StickyPipelineScroll } from '@/components/sticky-pipeline';
import { Button } from '@/components/ui/button';

const FEATURES = [
  {
    title: 'Search that scales',
    description:
      'Pulls live papers from ArXiv and handles rate limits, so you start with the full field, not a truncated sample.',
  },
  {
    title: 'Structure that thinks',
    description:
      'Embeddings and Hybrid TF-IDF + Cosine similarity group papers by meaning, not by keyword overlap.',
  },
  {
    title: 'Conflicts that count',
    description:
      'NLI detects real contradictions between claims. Not cosine similarity dressed up as insight.',
  },
  {
    title: 'Claims you can defend',
    description:
      'Every statement traces to a source abstract. Inline citations you can click, verify, and cite yourself.',
  },
];

const STATS = [
  { value: '6', label: 'pipeline stages' },
  { value: '100%', label: 'source-grounded' },
  { value: 'NLI', label: 'conflict detection' },
  { value: 'Live', label: 'streaming output' },
];

interface LandingPageProps {
  onStart: () => void;
}

export function LandingPage({ onStart }: LandingPageProps) {
  const heroRef = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({
    target: heroRef,
    offset: ['start start', 'end start'],
  });

  const visualOpacity = useTransform(scrollYProgress, [0, 0.6], [1, 0.25]);
  const visualY = useTransform(scrollYProgress, [0, 1], [0, 48]);

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.3 }}
      className="min-h-screen"
    >
      <MaterialAppBar
        title=""
        left={<PiscesLogo size="sm" />}
        right={
          <Button variant="secondary" size="sm" onClick={onStart}>
            Open workspace
          </Button>
        }
      />

      <main>
        <section
          ref={heroRef}
          className="relative overflow-hidden px-5 pb-12 pt-14 md:pb-20 md:pt-20"
        >
          <div className="hero-ambient pointer-events-none absolute inset-0" aria-hidden />

          <div className="relative mx-auto max-w-[980px] text-center">
            <ScrollReveal>
              <p className="section-eyebrow">Research intelligence</p>
              <h1 className="mx-auto mt-4 max-w-4xl text-[2.75rem] font-semibold leading-[1.02] tracking-tight sm:text-6xl md:text-7xl md:leading-[1.02]">
                <span className="block">Research at the speed of</span>
                <span className="mt-1 block bg-gradient-to-r from-foreground via-foreground to-primary bg-clip-text text-transparent">
                  insight.
                </span>
              </h1>
              <p className="mx-auto mt-6 max-w-xl text-lg text-muted-foreground md:text-xl md:leading-relaxed">
                Pisces searches ArXiv, maps the themes, finds where papers disagree, and writes the
                review you&apos;d spend months building. In minutes.
              </p>
              <div className="mt-8 flex flex-col items-center justify-center gap-4 sm:flex-row">
                <Button size="lg" onClick={onStart}>
                  Start your review
                </Button>
                <Button variant="secondary" size="lg" asChild>
                  <a href="#features">
                    See how it works
                    <ChevronRight className="h-4 w-4" />
                  </a>
                </Button>
              </div>
            </ScrollReveal>

            <motion.div style={{ opacity: visualOpacity, y: visualY }} className="will-change-transform">
              <HeroVisual />
            </motion.div>

            <ScrollRevealStagger className="mx-auto mt-2 grid max-w-lg grid-cols-2 gap-6 sm:grid-cols-4 sm:gap-4">
              {STATS.map((stat) => (
                <ScrollRevealItem key={stat.label} className="text-center">
                  <p className="text-xl font-semibold tracking-tight text-foreground md:text-2xl">
                    {stat.value}
                  </p>
                  <p className="mt-0.5 text-xs text-muted-foreground">{stat.label}</p>
                </ScrollRevealItem>
              ))}
            </ScrollRevealStagger>
          </div>
        </section>

        <ScrollMarquee />

        <WaveDivider />

        <section id="features" className="px-5 py-20 md:py-28">
          <div className="mx-auto max-w-[980px]">
            <ScrollReveal className="mx-auto max-w-lg text-center">
              <p className="section-eyebrow">Why researchers switch</p>
              <h2 className="mt-2 text-3xl font-semibold tracking-tight md:text-4xl">
                Depth over demos.
              </h2>
              <p className="mt-4 text-base md:text-lg">
                Chatbots summarize. Pisces investigates with the same rigor you&apos;d expect from a
                PhD-level survey, delivered in minutes.
              </p>
            </ScrollReveal>

            <ScrollRevealStagger className="mt-16 grid gap-px overflow-hidden rounded-xl border border-border bg-border md:grid-cols-2">
              {FEATURES.map((feature) => (
                <ScrollRevealItem key={feature.title} className="bg-background p-8 md:p-10">
                  <h3 className="text-lg font-semibold tracking-tight">{feature.title}</h3>
                  <p className="mt-2 text-[15px] leading-relaxed">{feature.description}</p>
                </ScrollRevealItem>
              ))}
            </ScrollRevealStagger>
          </div>
        </section>

        <WaveDivider />

        <StickyPipelineScroll />

        <section className="px-5 pb-24 pt-8 md:pb-32">
          <ScrollReveal className="mx-auto max-w-[980px] text-center">
            <h2 className="text-3xl font-semibold tracking-tight md:text-4xl">
              Stop summarizing. Start synthesizing.
            </h2>
            <p className="mx-auto mt-4 max-w-md text-base">
              Prompt engineering. Diffusion models. Protein folding. Any topic, one query, a
              structured review with citations you can trust.
            </p>
            <Button size="lg" className="mt-8" onClick={onStart}>
              Open workspace
            </Button>
          </ScrollReveal>
        </section>
      </main>

      <footer className="border-t border-border px-5 py-8">
        <div className="mx-auto flex max-w-[980px] items-center justify-between text-xs text-muted-foreground">
          <PiscesLogo size="sm" />
          <span>Grounded research, delivered.</span>
        </div>
      </footer>
    </motion.div>
  );
}
