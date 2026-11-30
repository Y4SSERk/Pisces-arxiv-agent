import { useRef, type MouseEvent } from 'react';
import {
  motion,
  useMotionValue,
  useSpring,
  useTransform,
  useTime,
} from 'framer-motion';

const LAYERS = [
  {
    label: 'Search',
    rotateX: 5,
    rotateY: -6,
    z: -18,
    opacity: 0.45,
    scale: 0.94,
  },
  {
    label: 'Cluster',
    rotateX: 3,
    rotateY: -3,
    z: 18,
    opacity: 0.72,
    scale: 0.97,
  },
  {
    label: 'Synthesize',
    rotateX: 0,
    rotateY: 0,
    z: 44,
    opacity: 1,
    scale: 1,
  },
];

const SKELETON_ROWS = [100, 82, 64];

export function HeroVisual() {
  const ref = useRef<HTMLDivElement>(null);
  const mouseX = useMotionValue(0);
  const mouseY = useMotionValue(0);
  const time = useTime();

  const springX = useSpring(mouseX, { stiffness: 60, damping: 22, mass: 0.6 });
  const springY = useSpring(mouseY, { stiffness: 60, damping: 22, mass: 0.6 });

  const parallaxY = useTransform(springY, [-0.5, 0.5], [6, -6]);
  const parallaxX = useTransform(springX, [-0.5, 0.5], [-8, 8]);
  const autoRotateY = useTransform(time, (t) => Math.sin(t / 5000) * 2.5);
  const autoRotateX = useTransform(time, (t) => Math.cos(t / 5500) * 1.5);
  const combinedRotateY = useTransform(
    [parallaxX, autoRotateY],
    ([px, auto]) => Number(px) + Number(auto),
  );
  const combinedRotateX = useTransform(
    [parallaxY, autoRotateX],
    ([py, auto]) => Number(py) + Number(auto),
  );

  function handleMove(e: MouseEvent<HTMLDivElement>) {
    const el = ref.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    mouseX.set((e.clientX - rect.left) / rect.width - 0.5);
    mouseY.set((e.clientY - rect.top) / rect.height - 0.5);
  }

  function handleLeave() {
    mouseX.set(0);
    mouseY.set(0);
  }

  return (
    <div
      ref={ref}
      className="hero-scene relative mx-auto mt-12 h-[420px] w-full max-w-2xl select-none sm:mt-16 sm:h-[480px]"
      onMouseMove={handleMove}
      onMouseLeave={handleLeave}
      aria-hidden
    >
      <motion.div
        className="hero-glow pointer-events-none absolute left-1/2 top-1/2 h-56 w-56 -translate-x-1/2 -translate-y-1/2 rounded-full blur-3xl"
        animate={{ scale: [1, 1.08, 1], opacity: [0.35, 0.55, 0.35] }}
        transition={{ duration: 6, repeat: Infinity, ease: [0.45, 0, 0.55, 1] }}
      />
      <div className="hero-ring pointer-events-none absolute left-1/2 top-1/2 h-[300px] w-[300px] -translate-x-1/2 -translate-y-1/2 rounded-full sm:h-[340px] sm:w-[340px]" />

      <div className="absolute inset-0 flex items-center justify-center">
        <motion.div
          style={{
            rotateX: combinedRotateX,
            rotateY: combinedRotateY,
            transformStyle: 'preserve-3d',
          }}
          className="relative h-[280px] w-[240px] sm:h-[300px] sm:w-[260px]"
        >
          {LAYERS.map((layer, i) => (
            <motion.div
              key={layer.label}
              initial={{ opacity: 0, z: layer.z - 40, scale: 0.92 }}
              animate={{
                opacity: layer.opacity,
                y: [0, -3, 0, 3, 0],
                scale: layer.scale,
              }}
              transition={{
                opacity: { duration: 1, delay: 0.15 * i, ease: [0.22, 1, 0.36, 1] },
                y: {
                  duration: 7 + i,
                  repeat: Infinity,
                  ease: [0.45, 0, 0.55, 1],
                  delay: i * 0.4,
                },
                scale: { duration: 1, delay: 0.15 * i, ease: [0.22, 1, 0.36, 1] },
              }}
              className={`hero-layer absolute inset-0 overflow-hidden rounded-2xl border bg-[#1d1d1f] p-5 ${
                i === LAYERS.length - 1
                  ? 'border-primary/25 hero-layer-front'
                  : 'border-white/8'
              }`}
              style={{
                transform: `rotateX(${layer.rotateX}deg) rotateY(${layer.rotateY}deg) translateZ(${layer.z}px)`,
                zIndex: i,
              }}
            >
              <div className="mb-5 flex items-center justify-between">
                <span className="text-[10px] font-semibold uppercase tracking-[0.2em] text-primary">
                  {layer.label}
                </span>
                <motion.span
                  className="h-1.5 w-1.5 rounded-full bg-primary/80"
                  animate={{ opacity: [0.35, 0.85, 0.35] }}
                  transition={{
                    duration: 3.5,
                    repeat: Infinity,
                    ease: [0.45, 0, 0.55, 1],
                    delay: i * 0.3,
                  }}
                />
              </div>

              <div className="space-y-2.5">
                {SKELETON_ROWS.map((width, rowIdx) => (
                  <motion.div
                    key={`${layer.label}-${rowIdx}`}
                    className="h-8 rounded-lg bg-white/[0.04]"
                    style={{ width: `${width}%` }}
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    transition={{
                      delay: 0.4 + i * 0.15 + rowIdx * 0.1,
                      duration: 0.8,
                      ease: [0.22, 1, 0.36, 1],
                    }}
                  />
                ))}
              </div>

              {i === LAYERS.length - 1 && (
                <div className="mt-5 space-y-2">
                  <div className="h-px w-full bg-border" />
                  <div className="h-px w-4/5 bg-border/70" />
                  <div className="h-px w-3/5 bg-primary/50" />
                </div>
              )}
            </motion.div>
          ))}
        </motion.div>
      </div>
    </div>
  );
}
