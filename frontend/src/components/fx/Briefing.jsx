import { useEffect, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'motion/react';

const STEP = 7000;

/**
 * The morning briefing: a few facts computed from the data, one at a time, each with where to act.
 * Plays on its own, pauses under the pointer or keyboard focus; arrows and the progress segments jump.
 * items: [{ figure, unit, text, cta, onOpen }]
 */
export default function Briefing({ items }) {
  const [i, setI] = useState(0);
  const [paused, setPaused] = useState(false);
  const still = useReducedMotion();
  const n = items.length;

  useEffect(() => {
    if (paused || n < 2) return undefined;
    const t = setTimeout(() => setI((k) => (k + 1) % n), STEP);
    return () => clearTimeout(t);
  }, [i, paused, n]);
  if (!n) return null;
  const it = items[i % n];
  const go = (k) => setI((k + n) % n);

  return (
    <section className="nv-brief" aria-roledescription="carousel" aria-label="What to know today"
      onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)} onBlur={() => setPaused(false)}
      onKeyDown={(e) => { if (e.key === 'ArrowRight') go(i + 1); if (e.key === 'ArrowLeft') go(i - 1); }}>
      <div className="nv-brief-head">
        <span className="t">Briefing</span>
        <span className="c">{(i % n) + 1} / {n}</span>
        <div className="nv-brief-bars" role="tablist" aria-label="Facts">
          {items.map((_, k) => (
            <button key={k} type="button" role="tab" aria-selected={k === i % n} aria-label={`Fact ${k + 1}`} onClick={() => go(k)}>
              <span className={k < i % n ? 'full' : k === i % n ? `run${paused ? ' paused' : ''}` : ''} style={k === i % n ? { animationDuration: `${STEP}ms` } : null} key={k === i % n ? `r${i}` : 'x'} />
            </button>
          ))}
        </div>
        <div className="nv-brief-nav">
          <button type="button" aria-label="Previous fact" onClick={() => go(i - 1)}><span className="icon">chevron_left</span></button>
          <button type="button" aria-label="Next fact" onClick={() => go(i + 1)}><span className="icon">chevron_right</span></button>
        </div>
      </div>
      <div className="nv-brief-body" aria-live={paused ? 'polite' : 'off'}>
        <AnimatePresence mode="wait" initial={false}>
          <motion.div key={i} className="nv-brief-item"
            initial={still ? false : { opacity: 0, y: 10, filter: 'blur(4px)' }} animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
            exit={still ? undefined : { opacity: 0, y: -8, filter: 'blur(4px)' }} transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}>
            <div className="fig">{it.figure}{it.unit && <small>{it.unit}</small>}</div>
            <p>{it.text}</p>
            {it.onOpen && <button type="button" className="go" onClick={it.onOpen}>{it.cta}<span className="icon">arrow_forward</span></button>}
          </motion.div>
        </AnimatePresence>
      </div>
    </section>
  );
}
