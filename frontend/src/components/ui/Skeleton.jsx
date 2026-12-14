/**
 * Skeletons: a soft, quiet drawing of the page that is about to appear, block for block, so nothing jumps when
 * the data lands. One per page or panel; Bone is the brick they are built from.
 */
export function Bone({ w = '100%', h = 12, r = 6, className = '', style }) {
  return <span className={`sk ${className}`} style={{ width: w, height: h, borderRadius: r, ...style }} aria-hidden="true" />;
}
const Circle = ({ d = 30 }) => <Bone w={d} h={d} r={999} />;
const Lines = ({ n = 2, widths = ['92%', '70%', '84%', '60%'], h = 11, gap = 9 }) => (
  <div className="sk-col" style={{ gap }}>{Array.from({ length: n }, (_, i) => <Bone key={i} w={widths[i % widths.length]} h={h} />)}</div>
);
function Wrap({ children, label = 'Loading', className = '' }) {
  return <div className={`sk-wrap ${className}`} aria-busy="true" aria-label={label}>{children}</div>;
}
function Card({ head = true, tools = 0, children, className = '', style }) {
  return (
    <div className={`sk-card ${className}`} style={style}>
      {head && <div className="sk-card-head"><Bone w={170} h={16} />{tools > 0 && <div className="sk-row" style={{ gap: 8 }}>{Array.from({ length: tools }, (_, i) => <Bone key={i} w={86} h={30} r={8} />)}</div>}</div>}
      <div className="sk-card-body">{children}</div>
    </div>
  );
}
/** Table rows: each cell a title line over a smaller one, numbers right-aligned. */
export function SkTable({ rows = 8, cols = [1.2, 1.4, .7, 2, .9], rank = false, two = true }) {
  const grid = `${rank ? '34px ' : ''}${cols.map((c) => `${c}fr`).join(' ')}`;
  return (
    <div className="sk-table">
      <div className="sk-tr head" style={{ gridTemplateColumns: grid }}>
        {rank && <span />}{cols.map((_, i) => <Bone key={i} w={`${40 + ((i * 23) % 30)}%`} h={10} style={{ justifySelf: i >= cols.length - 1 ? 'end' : 'start' }} />)}
      </div>
      {Array.from({ length: rows }, (_, r) => (
        <div key={r} className="sk-tr" style={{ gridTemplateColumns: grid, '--k': r }}>
          {rank && <Bone w={26} h={26} r={7} />}
          {cols.map((_, i) => {
            const end = i === cols.length - 1;
            return (
              <div key={i} className="sk-col" style={{ gap: 7, alignItems: end ? 'flex-end' : 'flex-start' }}>
                <Bone w={`${end ? 55 : 50 + ((r * 13 + i * 29) % 40)}%`} h={12} />
                {two && <Bone w={`${end ? 40 : 30 + ((r * 7 + i * 17) % 35)}%`} h={9} />}
              </div>
            );
          })}
        </div>
      ))}
    </div>
  );
}
const Kpi = ({ orb = true }) => (
  <div className="sk-card sk-kpi">
    <div className="sk-row" style={{ gap: 10 }}>{orb && <Circle d={30} />}<Bone w="55%" h={14} /></div>
    <Bone w="62%" h={30} r={8} style={{ marginTop: 16 }} />
    <Bone w="80%" h={11} style={{ marginTop: 12 }} />
  </div>
);
const BarList = ({ n = 5 }) => (
  <div className="sk-col" style={{ gap: 16 }}>
    {Array.from({ length: n }, (_, i) => (
      <div key={i} className="sk-row" style={{ gap: 14 }}><Bone w="30%" h={11} /><Bone w="45%" h={8} r={4} /><Bone w="12%" h={11} style={{ marginLeft: 'auto' }} /></div>
    ))}
  </div>
);
/** A line chart about to draw: axis ticks and a soft wave. */
export function SkChart({ height = 300 }) {
  return (
    <div className="sk-chart" style={{ height }}>
      <div className="sk-chart-y">{Array.from({ length: 5 }, (_, i) => <Bone key={i} w={22} h={9} />)}</div>
      <div className="sk-chart-plot">
        {Array.from({ length: 5 }, (_, i) => <i key={i} style={{ top: `${i * 25}%` }} />)}
        <svg viewBox="0 0 400 100" preserveAspectRatio="none" aria-hidden="true"><path className="sk-wave" d="M0 55 C 40 40, 70 48, 100 46 S 160 36, 190 50 S 230 92, 250 60 S 300 30, 330 34 S 380 28, 400 30" /></svg>
      </div>
      <div className="sk-chart-x">{Array.from({ length: 11 }, (_, i) => <Bone key={i} w={26} h={9} />)}</div>
    </div>
  );
}

/* ---------------- pages ---------------- */

export function OverviewSkeleton() {
  return (
    <Wrap label="Loading the executive overview" className="cvx">
      <Bone w={290} h={30} r={8} />
      <div className="sk-grid" style={{ gridTemplateColumns: 'repeat(4, minmax(0,1fr))' }}>{Array.from({ length: 4 }, (_, i) => <Kpi key={i} />)}</div>
      <div className="sk-grid" style={{ gridTemplateColumns: 'repeat(3, minmax(0,1fr))' }}>{Array.from({ length: 3 }, (_, i) => <Kpi key={i} />)}</div>
      <div className="sk-grid" style={{ gridTemplateColumns: 'minmax(0,2fr) minmax(320px,.85fr)' }}>
        <Card tools={2}><SkChart height={340} /></Card>
        <Card>
          <div className="sk-col" style={{ alignItems: 'center', gap: 22, paddingTop: 10 }}>
            <span className="sk sk-ring" aria-hidden="true" />
            <div className="sk-col" style={{ gap: 16, width: '100%' }}>{Array.from({ length: 3 }, (_, i) => <div key={i} className="sk-row" style={{ justifyContent: 'space-between' }}><Bone w="45%" h={12} /><Bone w="22%" h={12} /></div>)}</div>
            <Bone w="100%" h={42} r={9} />
          </div>
        </Card>
      </div>
      <div className="sk-grid" style={{ gridTemplateColumns: 'minmax(0,.9fr) minmax(0,1.1fr)' }}>
        <Card><div className="sk-col" style={{ gap: 14 }}>{Array.from({ length: 5 }, (_, i) => <div key={i} className="sk-row" style={{ gap: 13 }}><Circle d={42} /><Bone w={`${92 - i * 12}%`} h={46} r={10} /></div>)}</div></Card>
        <Card><div className="sk-bars">{[80, 68, 67, 64, 53, 44, 39, 36].map((h, i) => <span key={i} className="sk" style={{ height: `${h}%`, '--k': i }} />)}</div></Card>
      </div>
    </Wrap>
  );
}

/** The customers table as the CRM draws it: checkbox, avatar and reference, tags, owner, figures, meter, bars, date. */
export function CustomersSkeleton() {
  const cols = [180, 230, 130, 50, 110, 110, 60, 70, 170, 30];
  return (
    <Wrap label="Loading the customers" className="sk-crm">
      <div className="sk-crm-row head">{cols.map((w, i) => <Bone key={i} w={Math.min(w, i === 0 ? 90 : 70)} h={10} />)}</div>
      {Array.from({ length: 12 }, (_, r) => (
        <div key={r} className="sk-crm-row" style={{ '--k': r }}>
          <span className="sk-row" style={{ gap: 20, width: cols[0] }}><Bone w={16} h={16} r={4} /><span className="sk-row" style={{ gap: 8 }}><Circle d={20} /><Bone w={72} h={12} /></span></span>
          <span className="sk-row" style={{ gap: 3, width: cols[1] }}><Bone w={92} h={22} r={11} /><Bone w={84} h={22} r={11} /></span>
          <span className="sk-row" style={{ gap: 6, width: cols[2] }}><Circle d={20} /><Bone w={84} h={12} /></span>
          <Bone w={14} h={12} />
          <Bone w={70} h={12} />
          <span className="sk-row" style={{ gap: 8 }}><Bone w={74} h={14} r={2} /><Bone w={20} h={12} /></span>
          <Bone w={30} h={12} />
          <span className="sk-row" style={{ gap: 1, alignItems: 'flex-end', height: 14 }}>{[6, 9, 12, 10, 8, 12, 14, 11, 9, 13, 7].map((h, i) => <Bone key={i} w={4} h={h} r={1} />)}</span>
          <span className="sk-row" style={{ gap: 6, width: cols[8] }}><Bone w={14} h={14} r={3} /><Bone w={44} h={12} /><Bone w={60} h={12} /></span>
          <Bone w={16} h={4} r={2} />
        </div>
      ))}
    </Wrap>
  );
}

export function IrritantsSkeleton() {
  return (
    <Wrap label="Loading the irritants">
      <div className="sk-grid" style={{ gridTemplateColumns: 'repeat(4, minmax(0,1fr))' }}>{Array.from({ length: 4 }, (_, i) => (
        <div key={i} className="sk-card sk-kpi" style={{ minHeight: 196 }}><Bone w="45%" h={13} /><Bone w="40%" h={34} r={8} style={{ marginTop: 18 }} /><div style={{ marginTop: 16 }}><Lines n={2} /></div><Bone w={90} h={12} style={{ marginTop: 20 }} /></div>
      ))}</div>
      <div className="sk-grid" style={{ gridTemplateColumns: 'repeat(3, minmax(0,1fr))' }}>
        <Card><BarList n={5} /><div style={{ marginTop: 22 }}><Lines n={3} /></div></Card>
        <Card><Bone w="100%" h={10} r={5} /><div className="sk-col" style={{ gap: 16, marginTop: 22 }}>{Array.from({ length: 3 }, (_, i) => <div key={i} className="sk-row" style={{ gap: 12 }}><Bone w={10} h={10} r={3} /><Bone w="50%" h={12} /><Bone w="14%" h={12} style={{ marginLeft: 'auto' }} /></div>)}</div><Bone w="70%" h={22} r={6} style={{ marginTop: 24 }} /></Card>
        <Card><BarList n={2} /><div style={{ marginTop: 22 }}><Lines n={2} /></div></Card>
      </div>
      <div className="sk-grid" style={{ gridTemplateColumns: 'minmax(0,.9fr) minmax(0,1.6fr)' }}>
        <Card><Bone w="55%" h={28} r={8} /><div style={{ marginTop: 20 }}><BarList n={4} /></div></Card>
        <Card><SkTable rows={5} cols={[1.4, 1.6, 1]} two={false} /></Card>
      </div>
    </Wrap>
  );
}

export function PrioritySitesSkeleton() {
  return (
    <Wrap label="Loading the sites to fix first">
      <div className="sk-row" style={{ gap: 22, margin: '6px 0 16px' }}><Bone w={70} h={13} /><Bone w={170} h={13} /><Bone w={210} h={13} /><Bone w={140} h={13} style={{ marginLeft: 'auto' }} /></div>
      <div className="sk-inset"><Bone w="40%" h={12} /><Bone w="100%" h={8} r={4} style={{ margin: '14px 0' }} /><div className="sk-row" style={{ gap: 30, alignItems: 'flex-start' }}><div style={{ flex: 1 }}><Lines n={4} /></div><div style={{ flex: 1 }}><Lines n={4} /></div></div></div>
      <SkTable rows={7} cols={[1.3, .9, 1.2, 1.6, 1]} rank />
    </Wrap>
  );
}

export function PriorityCustomersSkeleton() {
  return <Wrap label="Loading the customers to call first"><div className="sk-row" style={{ margin: '6px 0 16px' }}><Bone w={300} h={13} /></div><SkTable rows={9} cols={[1, 1.3, .8, 1.8, 1]} /></Wrap>;
}

/** Scatter: axes and a cloud of dots. */
export function QuadrantSkeleton() {
  const dots = [[68, 28], [72, 40], [80, 30], [84, 46], [88, 36], [90, 58], [93, 62], [86, 70], [78, 64], [62, 52], [95, 74], [91, 80], [83, 82], [97, 86], [75, 78]];
  return (
    <Wrap label="Loading the network check">
      <div className="sk-scatter">
        <i style={{ left: '62%' }} /><i className="h" style={{ top: '66%' }} />
        {dots.map(([x, y], i) => <span key={i} className="sk" style={{ left: `${x}%`, top: `${y}%`, '--k': i }} />)}
      </div>
    </Wrap>
  );
}

export function HowScoresSkeleton() {
  return (
    <Wrap label="Loading how scores work">
      <Bone w={170} h={15} /><Bone w="55%" h={11} style={{ margin: '10px 0 16px' }} />
      <div className="sk-row" style={{ gap: 4 }}>{[50, 15, 15, 10, 10].map((w, i) => <Bone key={i} w="auto" h={6} r={3} style={{ flex: w }} />)}</div>
      <Bone w={220} h={15} style={{ margin: '34px 0 14px' }} />
      <div className="sk-grid" style={{ gridTemplateColumns: 'repeat(3, minmax(0,1fr))' }}>{Array.from({ length: 3 }, (_, i) => <div key={i} className="sk-card" style={{ padding: 18 }}><div className="sk-row" style={{ gap: 12 }}><Bone w={44} h={26} r={6} /><div style={{ flex: 1 }}><Lines n={2} /></div></div><Bone w="100%" h={4} r={2} style={{ marginTop: 16 }} /></div>)}</div>
      <Bone w={210} h={15} style={{ margin: '34px 0 14px' }} />
      <div className="sk-col" style={{ gap: 10 }}>{Array.from({ length: 4 }, (_, i) => <div key={i} className="sk-card sk-row" style={{ padding: '16px 18px', gap: 14 }}><Bone w={130} h={13} /><Bone w={90} h={22} r={11} /><Bone w={90} h={22} r={11} /><Bone w={90} h={22} r={11} /></div>)}</div>
    </Wrap>
  );
}

export function ListSkeleton({ rows = 6, icon = true, label = 'Loading' }) {
  return (
    <Wrap label={label}>
      <div className="sk-col" style={{ gap: 0 }}>{Array.from({ length: rows }, (_, i) => (
        <div key={i} className="sk-row sk-li" style={{ gap: 14, '--k': i }}>{icon && <Circle d={26} />}<div style={{ flex: 1 }}><Lines n={2} widths={['55%', '35%']} /></div><Bone w={70} h={11} /></div>
      ))}</div>
    </Wrap>
  );
}

export function ModelsSkeleton() {
  return <Wrap label="Loading the model cards"><div className="sk-col" style={{ gap: 12 }}>{Array.from({ length: 3 }, (_, i) => <div key={i} className="sk-card" style={{ padding: 18 }}><div className="sk-row" style={{ justifyContent: 'space-between' }}><Bone w={220} h={15} /><Bone w={80} h={22} r={11} /></div><div style={{ marginTop: 14 }}><Lines n={3} /></div></div>)}</div></Wrap>;
}

export function TableSkeleton({ rows = 12 }) {
  return <Wrap label="Loading the table"><div className="sk-card" style={{ padding: 0 }}><SkTable rows={rows} cols={[1.4, .8, .8, .8, .8, 1]} two={false} /></div></Wrap>;
}

/** The zones map before MapLibre is up: the map frame with its toolbars and legend in place. */
export function MapSkeleton() {
  return (
    <div className="nv-map sk-map" aria-busy="true" aria-label="Loading the map">
      <div className="sk-row" style={{ position: 'absolute', top: 14, left: 14, gap: 6 }}>{[90, 54, 46, 46, 62].map((w, i) => <Bone key={i} w={w} h={30} r={7} />)}</div>
      <div className="sk-row" style={{ position: 'absolute', top: 14, right: 14, gap: 6 }}>{[70, 80, 240].map((w, i) => <Bone key={i} w={w} h={30} r={7} />)}</div>
      <div className="sk-maplegend"><Bone w="70%" h={12} />{Array.from({ length: 5 }, (_, i) => <div key={i} className="sk-row" style={{ gap: 8 }}><Bone w={11} h={11} r={3} /><Bone w={`${40 + i * 6}%`} h={10} /></div>)}</div>
    </div>
  );
}

export function ActionPlanSkeleton() {
  return (
    <Wrap label="Loading the action plan">
      <div className="sk-grid" style={{ gridTemplateColumns: 'repeat(4, minmax(0,1fr))', gap: 0 }} >{Array.from({ length: 4 }, (_, i) => <div key={i} className="sk-cell"><Bone w={18} h={20} r={5} /><Bone w="60%" h={10} style={{ marginTop: 10 }} /></div>)}</div>
      <SkTable rows={2} cols={[1, 2, .9]} />
    </Wrap>
  );
}

/** Side panel of a zone or a customer: name, big score, a row of tiles, then a few sections. */
export function PanelSkeleton({ tiles = 4, kind = 'zone' }) {
  return (
    <Wrap label={`Loading the ${kind}`} className="sk-panel">
      <Bone w={80} h={10} /><Bone w={170} h={22} r={7} style={{ marginTop: 10 }} /><Bone w={110} h={10} style={{ marginTop: 10 }} />
      <div className="sk-row" style={{ gap: 26, margin: '22px 0 18px', alignItems: 'flex-end' }}>
        <div className="sk-col" style={{ gap: 10 }}><Bone w={110} h={44} r={9} /><Bone w={90} h={11} /></div>
        <div style={{ flex: 1 }}><Lines n={2} widths={['50%', '85%']} /></div>
      </div>
      <div className="sk-grid" style={{ gridTemplateColumns: `repeat(${tiles}, minmax(0,1fr))`, gap: 0 }}>{Array.from({ length: tiles }, (_, i) => <div key={i} className="sk-cell"><Bone w="55%" h={10} /><Bone w="45%" h={20} r={6} style={{ marginTop: 10 }} /></div>)}</div>
      <div className="sk-inset" style={{ marginTop: 18 }}><Bone w={120} h={12} /><div style={{ marginTop: 14 }}><Lines n={4} /></div></div>
      <Bone w={190} h={12} style={{ marginTop: 22 }} /><Bone w="100%" h={20} r={5} style={{ marginTop: 12 }} />
      <div style={{ marginTop: 14 }}><BarList n={3} /></div>
    </Wrap>
  );
}

export function TwinSkeleton() {
  return (
    <Wrap label="Loading the digital twin">
      <Bone w="100%" h={40} r={9} />
      <div className="sk-grid" style={{ gridTemplateColumns: 'repeat(3, minmax(0,1fr))', marginTop: 14 }}>{Array.from({ length: 3 }, (_, i) => <div key={i} className="sk-card" style={{ padding: 16 }}><Bone w="60%" h={14} /><Bone w="40%" h={26} r={7} style={{ marginTop: 14 }} /><div style={{ marginTop: 14 }}><Lines n={2} /></div></div>)}</div>
      <div className="sk-card" style={{ marginTop: 14, padding: 16 }}><SkChart height={200} /></div>
    </Wrap>
  );
}

/** Fallback for a block with no skeleton of its own: a card-shaped drawing, never bare lines. */
export function BlockSkeleton({ height = 160 }) {
  return <Wrap><div className="sk-card" style={{ padding: 18, minHeight: height }}><Bone w="35%" h={14} /><div style={{ marginTop: 16 }}><Lines n={3} /></div></div></Wrap>;
}
