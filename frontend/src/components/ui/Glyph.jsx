/**
 * The app's own icon set: one 24-unit grid, one 1.6 stroke, round caps and joins, currentColor.
 * Drawn for this product (views, owners, verdicts) so the chrome stops looking like a font of stock symbols.
 */
const P = {
  // views
  executive: <><rect x="3.5" y="3.5" width="7.5" height="9.5" rx="2" /><rect x="13" y="3.5" width="7.5" height="5.5" rx="2" /><rect x="13" y="11" width="7.5" height="9.5" rx="2" /><rect x="3.5" y="15" width="7.5" height="5.5" rx="2" /></>,
  zones: <><path d="M3.5 6.6 9 4.3l6 2.4 5.5-2.3v13.1L15 19.8l-6-2.4-5.5 2.3z" /><path d="M9 4.3v13.1M15 6.7v13.1" /></>,
  customers: <><circle cx="9" cy="8.2" r="3.1" /><path d="M3.4 19.4c.7-3.1 2.9-4.9 5.6-4.9s4.9 1.8 5.6 4.9" /><path d="M15.6 5.6a2.7 2.7 0 0 1 0 5.2M17.2 14.7c1.8.5 3 1.9 3.4 4" /></>,
  priorities: <><path d="M4 6.5h16M4 12h10.5M4 17.5h5.5" /><path d="m17.5 15.5 2.5 2.5-2.5 2.5" /></>,
  irritants: <><path d="M6.6 3.8h10.8a2.6 2.6 0 0 1 2.6 2.6v7a2.6 2.6 0 0 1-2.6 2.6h-6.1L6.8 19.7V16h-.2A2.6 2.6 0 0 1 4 13.4v-7a2.6 2.6 0 0 1 2.6-2.6z" /><path d="M12 7.2v3.6" /><circle cx="12" cy="13" r=".35" /></>,
  trust: <><path d="M12 3.3 18.8 6v5.2c0 4.3-2.8 7.7-6.8 9.5-4-1.8-6.8-5.2-6.8-9.5V6z" /><path d="m9 12 2.1 2.1 4-4.2" /></>,
  ask: <><path d="M11 4.2 12.5 8a2.2 2.2 0 0 0 1.3 1.3l3.8 1.5-3.8 1.5a2.2 2.2 0 0 0-1.3 1.3L11 17.4l-1.5-3.8a2.2 2.2 0 0 0-1.3-1.3l-3.8-1.5 3.8-1.5A2.2 2.2 0 0 0 9.5 8z" /><path d="M18.3 15.2v4.4M16.1 17.4h4.4" /></>,
  // owners and verdicts
  network: <><circle cx="12" cy="7.6" r="1.4" /><path d="M12 9.4 8.6 20.5M12 9.4l3.4 11.1M9.6 17.2h4.8" /><path d="M8.3 4.6a4.4 4.4 0 0 0 0 6M15.7 4.6a4.4 4.4 0 0 1 0 6M5.7 2.6a7.6 7.6 0 0 0 0 10M18.3 2.6a7.6 7.6 0 0 1 0 10" /></>,
  device: <><rect x="3.8" y="3.5" width="8.4" height="15.5" rx="2" /><path d="M7 16h2" /><rect x="14.3" y="10.5" width="6.4" height="8.5" rx="1.6" /><path d="M17.5 13.2v.01M16.5 16.3h2" /></>,
  customer_side: <><path d="M4.5 14.5V12a7.5 7.5 0 0 1 15 0v2.5" /><rect x="3.5" y="13" width="3.8" height="5.6" rx="1.4" /><rect x="16.7" y="13" width="3.8" height="5.6" rx="1.4" /><path d="M18.6 18.6c0 1.6-1.3 2.6-3 2.6H13" /></>,
  low_usage: <><path d="M4.6 17.2a8 8 0 1 1 14.8 0" /><path d="m12 13.4-4.3-2.6" /><circle cx="12" cy="13.4" r="1.3" /><path d="M7 20h10" /></>,
  // the digital twin: a model of the site, one face lit
  twin: <><path d="M12 3.4 19.4 7.7v8.6L12 20.6l-7.4-4.3V7.7z" /><path d="M4.6 7.7 12 12l7.4-4.3M12 12v8.6" /><path d="M12 12l7.4-4.3v8.6L12 20.6z" fill="currentColor" fillOpacity=".22" stroke="none" /></>,
  undetermined: <><circle cx="12" cy="12" r="8.4" strokeDasharray="2.6 2.9" /><path d="M9.9 9.7a2.2 2.2 0 1 1 3.1 2c-.6.3-1 .8-1 1.4v.4" /><circle cx="12" cy="16.4" r=".35" /></>,
};

export const GLYPHS = Object.keys(P);

export default function Glyph({ name, size = 20, stroke = 1.6, className = '', title }) {
  const g = P[name];
  if (!g) return null;
  return (
    <svg className={`nv-glyph ${className}`} width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth={stroke} strokeLinecap="round" strokeLinejoin="round" role={title ? 'img' : undefined}
      aria-hidden={title ? undefined : true} aria-label={title}>
      {title && <title>{title}</title>}
      {g}
    </svg>
  );
}

/** The CX Pulse mark: a pulse that dips, then recovers, on the orange tile. */
export function Mark({ size = 34 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 34 34" aria-hidden="true">
      <rect width="34" height="34" rx="9" fill="#ff7900" />
      <path d="M6 18h4.6l2.4-6.4 4.4 11.6 3-8.2 1.9 3h5.7" fill="none" stroke="#000" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
