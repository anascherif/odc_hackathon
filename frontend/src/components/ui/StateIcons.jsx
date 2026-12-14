import { AnimatePresence, motion, useReducedMotion } from 'motion/react';

/**
 * Icons that morph between two meaningful states, driven by the app's own state (never a timer):
 * send → sending → sent, working → done, copy → copied, retry spin, spark while thinking.
 * Same 24-unit grid, stroke and caps as Glyph; reduced motion jumps straight to the end state.
 */
const EASE = [0.32, 0.72, 0, 1];
const svg = (size, children, extra = {}) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8}
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...extra}>{children}</svg>
);

/** Send button: an up arrow that lifts off when sent, a ring while the answer comes, a check when it lands. */
export function SendStateIcon({ state = 'idle', size = 18 }) {
  const still = useReducedMotion();
  return svg(size, (
    <AnimatePresence mode="wait" initial={false}>
      {state === 'idle' && (
        <motion.g key="arrow" initial={still ? false : { y: 6, opacity: 0 }} animate={{ y: 0, opacity: 1 }}
          exit={still ? { opacity: 0 } : { y: -9, opacity: 0 }} transition={{ duration: 0.28, ease: EASE }}>
          <path d="M12 19V5.5" /><path d="m6.5 11 5.5-5.5 5.5 5.5" />
        </motion.g>
      )}
      {state === 'sending' && (
        <motion.g key="ring" initial={{ opacity: 0, scale: 0.6 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.6 }}
          transition={{ duration: 0.2 }} style={{ transformOrigin: '12px 12px' }}>
          <circle cx="12" cy="12" r="7" opacity={0.25} />
          <motion.circle cx="12" cy="12" r="7" strokeDasharray="12 32" animate={still ? {} : { rotate: 360 }}
            transition={{ duration: 0.9, repeat: Infinity, ease: 'linear' }} style={{ transformOrigin: '12px 12px' }} />
        </motion.g>
      )}
      {state === 'done' && (
        <motion.path key="check" d="m6 12.5 4 4 8-9" initial={still ? false : { pathLength: 0 }} animate={{ pathLength: 1 }}
          exit={{ opacity: 0 }} transition={{ duration: 0.32, ease: EASE }} />
      )}
    </AnimatePresence>
  ));
}

/** Working → done: a turning arc that closes into a ring and draws its check. failed draws a cross instead. */
export function WorkIcon({ done = false, failed = false, size = 16 }) {
  const still = useReducedMotion();
  return svg(size, (
    <>
      <motion.circle cx="12" cy="12" r="8.5" initial={still ? false : { pathLength: 0.72, opacity: 0.3 }}
        animate={done ? { pathLength: 1, opacity: 1 } : { pathLength: 0.72, opacity: 0.3 }} transition={{ duration: still ? 0 : 0.45 }} />
      {!done && (
        <motion.circle cx="12" cy="12" r="8.5" strokeDasharray="13 41" animate={still ? {} : { rotate: 360 }}
          transition={{ duration: 0.9, repeat: Infinity, ease: 'linear' }} style={{ transformOrigin: '12px 12px' }} />
      )}
      {done && !failed && (
        <motion.path d="m8.3 12.3 2.6 2.6 5-5.6" initial={still ? false : { pathLength: 0, opacity: 0 }} animate={{ pathLength: 1, opacity: 1 }}
          transition={{ duration: 0.35, delay: still ? 0 : 0.18, ease: EASE }} />
      )}
      {done && failed && (
        <motion.path d="m9.2 9.2 5.6 5.6m0-5.6-5.6 5.6" initial={still ? false : { pathLength: 0 }} animate={{ pathLength: 1 }}
          transition={{ duration: 0.3, delay: still ? 0 : 0.18 }} />
      )}
    </>
  ));
}

/** Copy → copied: the sheet's lines give way to a drawn check. */
export function CopyStateIcon({ copied = false, size = 16 }) {
  const still = useReducedMotion();
  return svg(size, (
    <>
      <rect x="7.5" y="6.5" width="11" height="13.5" rx="2.2" />
      <path d="M5.5 16.5V6.2A2.2 2.2 0 0 1 7.7 4h7.8" opacity={0.45} />
      <AnimatePresence mode="wait" initial={false}>
        {copied ? (
          <motion.path key="ok" d="m10 13.4 2.2 2.2 3.9-4.4" initial={still ? false : { pathLength: 0 }} animate={{ pathLength: 1 }}
            exit={{ opacity: 0 }} transition={{ duration: 0.28, ease: EASE }} />
        ) : (
          <motion.g key="lines" initial={still ? false : { opacity: 0 }} animate={{ opacity: 0.5 }} exit={{ opacity: 0 }} transition={{ duration: 0.18 }}>
            <path d="M10.5 11h5M10.5 14h5M10.5 17h3" />
          </motion.g>
        )}
      </AnimatePresence>
    </>
  ));
}

/** Retry: the loop turns once each time it is pressed (key changes with the count). */
export function RetryIcon({ turns = 0, size = 16 }) {
  const still = useReducedMotion();
  return svg(size, (
    <motion.g animate={{ rotate: still ? 0 : turns * 360 }} transition={{ duration: 0.6, ease: EASE }} style={{ transformOrigin: '12px 12px' }}>
      <path d="M19 12a7 7 0 1 1-2.05-4.95" /><path d="M19.2 4.5v3.6h-3.6" />
    </motion.g>
  ));
}

/** The assistant's spark: still at rest, its small star twinkles and the large one breathes while it thinks. */
export function SparkIcon({ busy = false, size = 19 }) {
  const still = useReducedMotion() || !busy;
  return svg(size, (
    <>
      <motion.path d="M11 4.2 12.5 8a2.2 2.2 0 0 0 1.3 1.3l3.8 1.5-3.8 1.5a2.2 2.2 0 0 0-1.3 1.3L11 17.4l-1.5-3.8a2.2 2.2 0 0 0-1.3-1.3l-3.8-1.5 3.8-1.5A2.2 2.2 0 0 0 9.5 8z"
        animate={still ? { scale: 1 } : { scale: [1, 0.86, 1] }} transition={{ duration: 1.4, repeat: still ? 0 : Infinity, ease: 'easeInOut' }}
        style={{ transformOrigin: '11px 10.8px' }} />
      <motion.path d="M18.3 15.2v4.4M16.1 17.4h4.4" animate={still ? { opacity: 1, rotate: 0 } : { opacity: [1, 0.25, 1], rotate: [0, 90, 90] }}
        transition={{ duration: 1.4, repeat: still ? 0 : Infinity, ease: 'easeInOut' }} style={{ transformOrigin: '18.3px 17.4px' }} />
    </>
  ));
}

/** New conversation: a sheet and a pen that gives a short stroke each time the chat is cleared. */
export function NewChatIcon({ turns = 0, size = 16 }) {
  const still = useReducedMotion();
  return svg(size, (
    <>
      <path d="M11 4.5H7A2.5 2.5 0 0 0 4.5 7v10A2.5 2.5 0 0 0 7 19.5h10a2.5 2.5 0 0 0 2.5-2.5v-4" />
      <motion.path key={turns} d="M17.6 3.9a1.9 1.9 0 0 1 2.7 2.7l-7.1 7.1-3.6.9.9-3.6z"
        initial={still || turns === 0 ? false : { rotate: -18, x: -1.5 }} animate={{ rotate: 0, x: 0 }}
        transition={{ type: 'spring', stiffness: 420, damping: 14 }} style={{ transformOrigin: '10.5px 13.5px' }} />
    </>
  ));
}
