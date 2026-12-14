import { motion, useReducedMotion } from 'motion/react';

/**
 * NetVision mark: Orange's square, an "N" drawn as one stroke whose right stem rises higher than the left
 * (a signal getting stronger), and a dot above it: the live pulse of "CX Pulse".
 * Hover: the N retraces itself and the dot sends out one ring. Reduced motion keeps it still.
 */
const N = 'M10.2 24.6V13.6l13.6 11V14.2';

export default function LogoMark({ size = 34 }) {
  const still = useReducedMotion();
  const v = (hover) => (still ? {} : { rest: {}, hover });
  return (
    <motion.svg width={size} height={size} viewBox="0 0 34 34" aria-hidden="true" className="nv-mark" initial="rest" animate="rest" whileHover="hover">
      <rect width="34" height="34" rx="9" fill="#ff7900" />
      <motion.path d={N} fill="none" stroke="#000" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round"
        variants={v({ pathLength: [1, 0, 1], transition: { duration: 0.7, times: [0, 0.01, 1], ease: [0.65, 0, 0.35, 1] } })} />
      <motion.circle cx="23.8" cy="8.6" r="5" fill="none" stroke="#000" strokeWidth="1.2" initial={{ opacity: 0, scale: 0.42 }}
        variants={v({ opacity: [0, 0.7, 0], scale: [0.42, 0.42, 1.3], transition: { duration: 0.8, delay: 0.4, times: [0, 0.06, 1], ease: 'easeOut' } })} />
      <motion.circle cx="23.8" cy="8.6" r="2.1" fill="#000"
        variants={v({ scale: [1, 1.35, 1], transition: { duration: 0.4, delay: 0.45 } })} />
    </motion.svg>
  );
}
