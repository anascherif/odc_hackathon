import { AnimatePresence, motion } from 'motion/react';

/**
 * Icons that answer the hand and the app:
 * - state (send → sending → sent, working → done, copy → copied, retry turns) comes from props, never a timer;
 * - hover and press come from the parent: wrap the icon in <IconButton> (or any motion element with
 *   initial="rest" animate="rest" whileHover="hover" whileTap="tap") and each icon moves its own parts.
 * Same 24-unit grid, stroke and caps as Glyph. <MotionConfig reducedMotion="user"> above them drops the movement.
 */
const EASE = [0.32, 0.72, 0, 1];
const SPRING = { type: 'spring', stiffness: 520, damping: 22 };
const svg = (size, children) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.7}
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" style={{ overflow: 'visible' }}>{children}</svg>
);
const O = (x, y) => ({ transformOrigin: `${x}px ${y}px`, transformBox: 'view-box' });

/** A button whose icon reacts: hover, press and keyboard focus all drive the icon's variants. */
export function IconButton({ children, className = '', ...rest }) {
  return (
    <motion.button type="button" className={className} initial="rest" animate="rest" whileHover="hover" whileTap="tap" whileFocus="hover" {...rest}>
      {children}
    </motion.button>
  );
}

/** Send: the arrow rises on hover and dips on press; once sent it lifts off, a ring turns, then a check lands. */
export function SendStateIcon({ state = 'idle', size = 18 }) {
  return svg(size, (
    <motion.g variants={{ rest: { y: 0, scale: 1 }, hover: { y: -2 }, tap: { scale: 0.82, y: 1 } }} transition={SPRING} style={O(12, 12)}>
      <AnimatePresence mode="wait" initial={false}>
        {state === 'idle' && (
          <motion.g key="arrow" initial={{ y: 7, opacity: 0 }} animate={{ y: 0, opacity: 1 }} exit={{ y: -10, opacity: 0 }} transition={{ duration: 0.28, ease: EASE }}>
            <path d="M12 19V5.5" /><path d="m6.5 11 5.5-5.5 5.5 5.5" />
          </motion.g>
        )}
        {state === 'sending' && (
          <motion.g key="ring" initial={{ opacity: 0, scale: 0.5 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: 0.5 }} transition={{ duration: 0.2 }} style={O(12, 12)}>
            <circle cx="12" cy="12" r="7" opacity={0.25} />
            <motion.circle cx="12" cy="12" r="7" strokeDasharray="12 32" animate={{ rotate: 360 }} transition={{ duration: 0.9, repeat: Infinity, ease: 'linear' }} style={O(12, 12)} />
          </motion.g>
        )}
        {state === 'done' && (
          <motion.path key="check" d="m6 12.5 4 4 8-9" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.32, ease: EASE }} />
        )}
      </AnimatePresence>
    </motion.g>
  ));
}

/** Working → done: a turning arc closes into a ring and draws its check, or a cross when every tool failed. */
export function WorkIcon({ done = false, failed = false, size = 16 }) {
  return svg(size, (
    <>
      <motion.circle cx="12" cy="12" r="8.5" initial={{ pathLength: 0.72, opacity: 0.3 }}
        animate={done ? { pathLength: 1, opacity: 1 } : { pathLength: 0.72, opacity: 0.3 }} transition={{ duration: 0.45 }} />
      {!done && (
        <motion.circle cx="12" cy="12" r="8.5" strokeDasharray="13 41" animate={{ rotate: 360 }}
          transition={{ duration: 0.9, repeat: Infinity, ease: 'linear' }} style={O(12, 12)} />
      )}
      {done && !failed && (
        <motion.path d="m8.3 12.3 2.6 2.6 5-5.6" initial={{ pathLength: 0, opacity: 0 }} animate={{ pathLength: 1, opacity: 1 }}
          transition={{ duration: 0.35, delay: 0.18, ease: EASE }} />
      )}
      {done && failed && (
        <motion.path d="m9.2 9.2 5.6 5.6m0-5.6-5.6 5.6" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.3, delay: 0.18 }} />
      )}
    </>
  ));
}

/** Copy: the two sheets part on hover; copied draws a check on the front one. */
export function CopyStateIcon({ copied = false, size = 16 }) {
  return svg(size, (
    <>
      <motion.path d="M5.5 16.5V6.2A2.2 2.2 0 0 1 7.7 4h7.8" opacity={0.5}
        variants={{ rest: { x: 0, y: 0 }, hover: { x: -1.4, y: -1.4 }, tap: { x: 0, y: 0 } }} transition={SPRING} />
      <motion.g variants={{ rest: { x: 0, y: 0, scale: 1 }, hover: { x: 0.8, y: 0.8 }, tap: { scale: 0.88 } }} transition={SPRING} style={O(13, 13)}>
        <rect x="7.5" y="6.5" width="11" height="13.5" rx="2.2" />
        <AnimatePresence mode="wait" initial={false}>
          {copied ? (
            <motion.path key="ok" d="m10 13.4 2.2 2.2 3.9-4.4" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.28, ease: EASE }} />
          ) : (
            <motion.path key="lines" d="M10.5 11h5M10.5 14h5M10.5 17h3" initial={{ opacity: 0 }} animate={{ opacity: 0.5 }} exit={{ opacity: 0 }} transition={{ duration: 0.18 }} />
          )}
        </AnimatePresence>
      </motion.g>
    </>
  ));
}

/** Retry: leans back on hover, turns a full loop each time it is pressed. */
export function RetryIcon({ turns = 0, size = 16 }) {
  return svg(size, (
    <motion.g variants={{ rest: { rotate: 0 }, hover: { rotate: -35 }, tap: { rotate: -60 } }} transition={SPRING} style={O(12, 12)}>
      <motion.g animate={{ rotate: turns * 360 }} transition={{ duration: 0.65, ease: EASE }} style={O(12, 12)}>
        <path d="M19 12a7 7 0 1 1-2.05-4.95" /><path d="M19.2 4.5v3.6h-3.6" />
      </motion.g>
    </motion.g>
  ));
}

/** The assistant's spark: hover makes it glint; while it reads, the large star breathes and the small one turns. */
export function SparkIcon({ busy = false, size = 19 }) {
  return svg(size, (
    <>
      <motion.g variants={{ rest: { scale: 1, rotate: 0 }, hover: { scale: 1.12, rotate: -8 }, tap: { scale: 0.9 } }} transition={SPRING} style={O(11, 10.8)}>
        <motion.path d="M11 4.2 12.5 8a2.2 2.2 0 0 0 1.3 1.3l3.8 1.5-3.8 1.5a2.2 2.2 0 0 0-1.3 1.3L11 17.4l-1.5-3.8a2.2 2.2 0 0 0-1.3-1.3l-3.8-1.5 3.8-1.5A2.2 2.2 0 0 0 9.5 8z"
          animate={busy ? { scale: [1, 0.86, 1] } : { scale: 1 }} transition={{ duration: 1.4, repeat: busy ? Infinity : 0, ease: 'easeInOut' }} style={O(11, 10.8)} />
      </motion.g>
      <motion.g variants={{ rest: { rotate: 0, scale: 1 }, hover: { rotate: 90, scale: 1.25 }, tap: { rotate: 180 } }} transition={SPRING} style={O(18.3, 17.4)}>
        <motion.path d="M18.3 15.2v4.4M16.1 17.4h4.4" animate={busy ? { opacity: [1, 0.25, 1], rotate: [0, 90, 90] } : { opacity: 1, rotate: 0 }}
          transition={{ duration: 1.4, repeat: busy ? Infinity : 0, ease: 'easeInOut' }} style={O(18.3, 17.4)} />
      </motion.g>
    </>
  ));
}

/** New conversation: the pen writes a short stroke on hover. */
export function NewChatIcon({ size = 16 }) {
  return svg(size, (
    <>
      <path d="M11 4.5H7A2.5 2.5 0 0 0 4.5 7v10A2.5 2.5 0 0 0 7 19.5h10a2.5 2.5 0 0 0 2.5-2.5v-4" />
      <motion.path d="M17.6 3.9a1.9 1.9 0 0 1 2.7 2.7l-7.1 7.1-3.6.9.9-3.6z"
        variants={{ rest: { rotate: 0, x: 0, y: 0 }, hover: { rotate: [0, -14, 6, 0], x: [0, -1, 1, 0], y: [0, 1, 0, 0] }, tap: { scale: 0.88 } }}
        transition={{ duration: 0.5 }} style={O(10.5, 13.5)} />
    </>
  ));
}

/** Close: the cross turns a quarter on hover. */
export function CloseIcon({ size = 16 }) {
  return svg(size, (
    <motion.path d="M6.5 6.5l11 11M17.5 6.5l-11 11" variants={{ rest: { rotate: 0, scale: 1 }, hover: { rotate: 90 }, tap: { scale: 0.8, rotate: 90 } }} transition={SPRING} style={O(12, 12)} />
  ));
}

/** Go: the arrow slides in on hover and pushes forward on press. */
export function GoIcon({ size = 15 }) {
  return svg(size, (
    <motion.g variants={{ rest: { x: -3, opacity: 0 }, hover: { x: 0, opacity: 1 }, tap: { x: 3, opacity: 1 } }} transition={SPRING}>
      <path d="M5 12h13" /><path d="M13 6l6 6-6 6" />
    </motion.g>
  ));
}
