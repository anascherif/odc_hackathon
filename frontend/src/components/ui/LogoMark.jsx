import { useRef } from 'react';
import { motion, useMotionValue, useReducedMotion, useSpring } from 'motion/react';

/**
 * NetVision mark: Orange's square, with an eye whose pupil is a sensor (a ring and a dot): vision of the network.
 * Hover: the eye blinks once and the pupil follows the pointer inside the eye. Reduced motion keeps it still.
 */
export default function LogoMark({ size = 34 }) {
  const still = useReducedMotion();
  const ref = useRef(null);
  const mx = useMotionValue(0);
  const my = useMotionValue(0);
  const px = useSpring(mx, { stiffness: 300, damping: 24 });
  const py = useSpring(my, { stiffness: 300, damping: 24 });
  const look = (e) => {
    if (still || !ref.current) return;
    const b = ref.current.getBoundingClientRect();
    mx.set(Math.max(-1, Math.min(1, (e.clientX - (b.left + b.width / 2)) / (b.width / 2))) * 2.6);
    my.set(Math.max(-1, Math.min(1, (e.clientY - (b.top + b.height / 2)) / (b.height / 2))) * 1.4);
  };
  const rest = () => { mx.set(0); my.set(0); };
  return (
    <motion.svg ref={ref} width={size} height={size} viewBox="0 0 34 34" aria-hidden="true" className="nv-mark"
      initial="rest" animate="rest" whileHover="hover" onPointerMove={look} onPointerLeave={rest}>
      <rect width="34" height="34" rx="9" fill="#ff7900" />
      <motion.g variants={still ? {} : { rest: { scaleY: 1 }, hover: { scaleY: [1, 0.08, 1], transition: { duration: 0.32, times: [0, 0.45, 1], ease: 'easeInOut' } } }}
        style={{ transformOrigin: '17px 17px', transformBox: 'view-box' }}>
        <path d="M6.2 17c2.9-4.6 6.5-6.9 10.8-6.9S24.9 12.4 27.8 17c-2.9 4.6-6.5 6.9-10.8 6.9S9.1 21.6 6.2 17z" fill="none" stroke="#000" strokeWidth="2.1" strokeLinejoin="round" />
        <motion.g style={{ x: px, y: py }}>
          <circle cx="17" cy="17" r="3.6" fill="none" stroke="#000" strokeWidth="2" />
          <circle cx="17" cy="17" r="1.15" fill="#000" />
        </motion.g>
      </motion.g>
    </motion.svg>
  );
}
