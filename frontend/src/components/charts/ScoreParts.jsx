import { grid, isNum } from '@/lib/format';

/** Global score as its three weighted parts (behaviour 0.4, QoS 0.2, QoE 0.4): each part's score on 0–100, the 65 line marked. */
export default function ScoreParts({ parts }) {
  return (
    <>
      <div className="nv-parts">
        {parts.map((p) => {
          const g = grid(p.score);
          return (
            <div key={p.key} className="nv-part" style={{ '--c': g.c }} title={`${p.label} (weight ${p.weight}): ${isNum(p.score) ? `${Math.round(p.score)}, ${g.label.toLowerCase()}` : 'not evaluated'}`}>
              <span className="w">{p.weight} ×</span>
              <span className="n">{p.label}</span>
              <b>{isNum(p.score) ? Math.round(p.score) : 'n.e.'}</b>
              <div className="nv-score-bar"><span style={{ width: `${isNum(p.score) ? Math.max(0, Math.min(100, p.score)) : 0}%` }} /><i /></div>
            </div>
          );
        })}
      </div>
      <div className="caption mt-2">Global = 0.4 × behaviour + 0.2 × QoS + 0.4 × QoE. Without QoE the score is partial and left out of averages.</div>
    </>
  );
}
