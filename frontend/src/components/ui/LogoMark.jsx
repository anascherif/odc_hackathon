import { useEffect } from 'react';
import { motion, useReducedMotion } from 'motion/react';

/**
 * NetVision mark: Orange's square, an "N" drawn as one stroke whose right stem rises higher than the left
 * (a signal getting stronger), and a dot above it: the live pulse of "CX Pulse".
 * It draws itself once when the app opens, then stays still: no hover effect, no replay on page changes.
 * Reduced motion shows it still from the start.
 */
const N = 'M10.2 24.6V13.6l13.6 11V14.2';
let played = false; // once per app load, not once per page

export default function LogoMark({ size = 34 }) {
  const reduced = useReducedMotion();
  const still = reduced || played;
  useEffect(() => { played = true; }, []);
  const from = (x) => (still ? false : x);
  return (
    <svg width={size} height={size} viewBox="0 0 34 34" aria-hidden="true" className="nv-mark">
      <rect width="34" height="34" rx="9" fill="#ff7900" />
      <motion.path d={N} fill="none" stroke="#000" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round"
        initial={from({ pathLength: 0 })} animate={{ pathLength: 1 }} transition={{ duration: 0.8, delay: 0.15, ease: [0.65, 0, 0.35, 1] }} />
      {!still && (
        <motion.circle cx="23.8" cy="8.6" r="5" fill="none" stroke="#000" strokeWidth="1.2"
          initial={{ opacity: 0, scale: 0.42 }} animate={{ opacity: [0, 0.7, 0], scale: [0.42, 0.42, 1.3] }}
          transition={{ duration: 0.8, delay: 0.95, times: [0, 0.06, 1], ease: 'easeOut' }} />
      )}
      <motion.circle cx="23.8" cy="8.6" r="2.1" fill="#000"
        initial={from({ scale: 0 })} animate={{ scale: 1 }} transition={{ type: 'spring', stiffness: 420, damping: 14, delay: 0.85 }} />
    </svg>
  );
}
