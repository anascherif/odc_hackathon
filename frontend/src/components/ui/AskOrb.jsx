import { useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import { SparkIcon } from '@/components/ui/StateIcons';

/**
 * The assistant's button: the dock's own material (a quiet round key) with the orange spark.
 * Hover lets the spark glint, press dips it, open marks it on; while the assistant works a thin arc circles it.
 */
export default function AskOrb({ onClick, busy = false, open = false, label = 'Ask NetVision', keys = 'Ctrl J' }) {
  const [tip, setTip] = useState(false);
  return (
    <motion.button type="button" className={`nv-askbtn${open ? ' on' : ''}${busy ? ' busy' : ''}`} onClick={onClick}
      aria-label={`${label} (${keys})`} aria-expanded={open} aria-keyshortcuts="Control+J Meta+J"
      initial="rest" animate="rest" whileHover="hover" whileTap="tap"
      onPointerEnter={() => setTip(true)} onPointerLeave={() => setTip(false)} onFocus={() => setTip(true)} onBlur={() => setTip(false)}>
      <SparkIcon busy={busy} size={20} />
      {busy && (
        <svg className="nv-askbtn-arc" viewBox="0 0 48 48" aria-hidden="true">
          <circle cx="24" cy="24" r="22.5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeDasharray="22 120" />
        </svg>
      )}
      <AnimatePresence>
        {tip && !open && (
          <motion.span className="nv-dock-tip" aria-hidden="true" initial={{ opacity: 0, x: -3 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0 }}
            transition={{ duration: 0.12 }}>{label}<kbd>{keys}</kbd></motion.span>
        )}
      </AnimatePresence>
    </motion.button>
  );
}
