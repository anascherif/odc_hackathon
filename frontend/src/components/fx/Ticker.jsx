import { useEffect, useRef } from 'react';
import { animate, useInView, useReducedMotion } from 'motion/react';

const nf = (d) => new Intl.NumberFormat('en-US', { maximumFractionDigits: d, minimumFractionDigits: d });

/**
 * A figure that counts up to its value the first time it is seen, then eases between values when filters change.
 * The final text is always the exact formatted value, so screen readers and copy-paste read the real number.
 */
export default function Ticker({ value, digits = 0, format, duration = 0.9 }) {
  const el = useRef(null);
  const from = useRef(0);
  const seen = useInView(el, { once: true, margin: '-40px' });
  const still = useReducedMotion();
  const fmt = format || ((v) => nf(digits).format(v));

  useEffect(() => {
    const node = el.current;
    if (!node) return undefined;
    if (value == null || Number.isNaN(value)) { node.textContent = '—'; return undefined; }
    // off screen: show the real value (nobody sees it), keep the count-up for when it scrolls in
    if (!seen) { node.textContent = fmt(value); return undefined; }
    if (still) { node.textContent = fmt(value); from.current = value; return undefined; }
    const ctl = animate(from.current, value, {
      duration, ease: [0.22, 1, 0.36, 1],
      onUpdate: (v) => { node.textContent = fmt(v); },
      onComplete: () => { node.textContent = fmt(value); },
    });
    from.current = value;
    return () => ctl.stop();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value, seen, still]);

  // React owns the span, the effect owns its text: mixing both left stale numbers on screen
  return <span ref={el} className="nv-ticker" />;
}
