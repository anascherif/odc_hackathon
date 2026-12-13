import { grid, isNum } from '@/lib/format';

/** Global score as three weighted segments: behaviour 0.4, QoS 0.2, QoE 0.4. */
export default function ScoreParts({ parts }) {
  return (
    <>
      <div className="nv-stack" style={{ height: 30 }}>
        {parts.map((p) => {
          const g = grid(p.score);
          return (
            <div key={p.key} style={{ width: `${p.weight * 100}%`, background: g.c }} title={`${p.label} (weight ${p.weight}): ${isNum(p.score) ? Math.round(p.score) : 'not evaluated'}`}>
              {p.label} {isNum(p.score) ? Math.round(p.score) : 'n.e.'}
            </div>
          );
        })}
      </div>
      <div className="caption mt-2">Global = 0.4 × behaviour + 0.2 × QoS + 0.4 × QoE. Without QoE the score is partial and left out of averages.</div>
    </>
  );
}
