import { grid, isNum } from '@/lib/format';

/** Global score as three weighted segments: behaviour 0.4, QoS 0.2, QoE 0.4. Each segment's colour is its own level. */
export default function ScoreParts({ parts }) {
  return (
    <>
      <div className="nv-stack" style={{ height: 26 }}>
        {parts.map((p) => {
          const g = grid(p.score);
          return (
            <div key={p.key} style={{ width: `${p.weight * 100}%`, background: g.bg, color: g.fg, borderRight: '2px solid #fff' }} title={`${p.label} (weight ${p.weight}): ${isNum(p.score) ? Math.round(p.score) : 'not evaluated'}`}>
              {p.label} {isNum(p.score) ? Math.round(p.score) : 'n.e.'}
            </div>
          );
        })}
      </div>
      <div className="caption mt-1">Global = 0.4 × behaviour + 0.2 × QoS + 0.4 × QoE. Without QoE, the score is partial and left out of averages.</div>
    </>
  );
}
