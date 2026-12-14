import { useState } from 'react';
import { AnimatePresence, motion, useMotionTemplate, useMotionValue, useReducedMotion, useSpring, useTransform } from 'motion/react';

/**
 * The assistant's button: a small lit sphere. It tilts toward the pointer (3D), its highlight slides the
 * other way like a real reflection, it squashes on press, and its inner light turns faster while the
 * assistant works. Reduced motion keeps the sphere and drops the tilt and the turning light.
 */
export default function AskOrb({ onClick, busy = false, label = 'Ask NetVision', keys = 'Ctrl J' }) {
  const still = useReducedMotion();
  const [tip, setTip] = useState(false);
  const px = useMotionValue(0);
  const py = useMotionValue(0);
  const spring = { stiffness: 260, damping: 18, mass: 0.6 };
  const rotateY = useSpring(useTransform(px, [-1, 1], [-22, 22]), spring);
  const rotateX = useSpring(useTransform(py, [-1, 1], [22, -22]), spring);
  const hx = useSpring(useTransform(px, [-1, 1], [22, 48]), spring);
  const hy = useSpring(useTransform(py, [-1, 1], [18, 42]), spring);
  const light = useMotionTemplate`radial-gradient(circle at ${hx}% ${hy}%, #fff4e8 0 5%, #ffc48a 16%, #ff8a1f 38%, #ff7900 52%, #c84d00 78%, #6b2400 100%)`;
  const shine = useMotionTemplate`radial-gradient(ellipse 42% 30% at ${hx}% ${hy}%, rgba(255,255,255,.9), rgba(255,255,255,0) 70%)`;

  const move = (e) => {
    if (still) return;
    const b = e.currentTarget.getBoundingClientRect();
    px.set(Math.max(-1, Math.min(1, ((e.clientX - b.left) / b.width) * 2 - 1)));
    py.set(Math.max(-1, Math.min(1, ((e.clientY - b.top) / b.height) * 2 - 1)));
  };
  const leave = () => { px.set(0); py.set(0); setTip(false); };

  return (
    <motion.button type="button" className={`nv-askorb${busy ? ' busy' : ''}`} onClick={onClick} aria-label={`${label} (${keys})`}
      aria-keyshortcuts="Control+J Meta+J" onPointerMove={move} onPointerEnter={() => setTip(true)} onPointerLeave={leave}
      onFocus={() => setTip(true)} onBlur={() => setTip(false)}
      whileHover={still ? undefined : { scale: 1.08 }} whileTap={still ? undefined : { scale: 0.88 }} transition={{ type: 'spring', stiffness: 500, damping: 22 }}>
      <motion.span className="nv-askorb-ball" style={{ rotateX, rotateY, transformPerspective: 220, backgroundImage: light }}>
        <span className="swirl" aria-hidden="true" />
        <motion.span className="shine" aria-hidden="true" style={{ backgroundImage: shine }} />
      </motion.span>
      <span className="nv-askorb-floor" aria-hidden="true" />
      <AnimatePresence>
        {tip && (
          <motion.span className="nv-dock-tip" aria-hidden="true" initial={{ opacity: 0, x: -6, scale: 0.96 }} animate={{ opacity: 1, x: 0, scale: 1 }}
            exit={{ opacity: 0, x: -4, transition: { duration: 0.12 } }} transition={{ type: 'spring', stiffness: 600, damping: 32 }}>
            {label}<kbd>{keys}</kbd>
          </motion.span>
        )}
      </AnimatePresence>
    </motion.button>
  );
}
