/**
 * Orb: a compact "the assistant is working" mark (after Halaska Kit's Orb), on our tokens and CSS.
 * Geometry lives on a 24px stage scaled to `size`; dots are currentColor, so the parent sets the colour.
 * Variants: pulse (radial wave), orbit (comet ring), sweep (left-to-right band), globe (spinning track).
 * Keyframes are nv-orb-* in app.css; reduced motion leaves the dots still at mid opacity.
 */
const STAGE = 24;
const LATTICE = Array.from({ length: 9 }, (_, i) => ({ x: i % 3, y: Math.floor(i / 3) }));
const RING = Array.from({ length: 8 }, (_, i) => i);

export default function Orb({ variant = 'pulse', size = 20, label, className = '' }) {
  let cells;
  if (variant === 'pulse' || variant === 'sweep') {
    cells = LATTICE.map(({ x, y }) => (
      <i key={`${x}${y}`} className="sw" style={{ left: x * 8 + 2, top: y * 8 + 2, width: 4, height: 4,
        animationDelay: `${Math.round(variant === 'pulse' ? Math.hypot(x - 1, y - 1) * 260 : x * 220)}ms` }} />
    ));
  } else if (variant === 'orbit') {
    cells = RING.map((i) => {
      const a = (i / 8) * Math.PI * 2;
      return <i key={i} className="sw orbit" style={{ left: 12 + Math.cos(a) * 9 - 1.75, top: 12 + Math.sin(a) * 9 - 1.75, width: 3.5, height: 3.5, animationDelay: `${-(i / 8) * 1.4}s` }} />;
    });
  } else {
    cells = RING.map((i) => <i key={i} className="gl" style={{ left: 10.25, top: 10.25, width: 3.5, height: 3.5, animationDelay: `${-(i / 8) * 3.2}s` }} />);
  }
  return (
    <span className={`nv-orb ${className}`} role="img" aria-label={label || 'Working'} style={{ width: size, height: size }}>
      <span className="stage" style={{ width: STAGE, height: STAGE, transform: `scale(${size / STAGE})` }}>{cells}</span>
    </span>
  );
}
