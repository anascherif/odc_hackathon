import { useId } from 'react';
import { LayoutGroup, motion } from 'motion/react';

/** Segmented control whose highlight slides to the chosen option. options: [[value, label, icon?]]. */
export default function Segmented({ options, value, onChange, label, size }) {
  const group = useId();
  return (
    <LayoutGroup id={group}>
      <div className={`nv-seg${size === 'sm' ? ' sm' : ''}`} role="radiogroup" aria-label={label}>
        {options.map(([v, l, icon]) => {
          const on = v === value;
          return (
            <button key={String(v)} type="button" role="radio" aria-checked={on} className={on ? 'on' : ''} onClick={() => !on && onChange(v)}>
              {on && <motion.span layoutId="seg" className="nv-seg-pill" transition={{ type: 'spring', stiffness: 520, damping: 40 }} />}
              <span className="nv-seg-l">{icon && <span className="icon">{icon}</span>}{l}</span>
            </button>
          );
        })}
      </div>
    </LayoutGroup>
  );
}
