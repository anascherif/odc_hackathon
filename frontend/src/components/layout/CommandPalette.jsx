import { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { useRouter } from 'next/router';
import { api } from '@/lib/api';
import { useFilters } from '@/state/filters';
import { score as fmtScore } from '@/lib/format';
import { TABS } from './TopBar';
import Glyph from '@/components/ui/Glyph';

// "g" then a letter jumps to a view, from anywhere outside a text field
const GO = { e: '/', z: '/zones', c: '/customers', p: '/priorities', i: '/irritants', t: '/trust' };

const typing = (el) => /input|textarea|select/i.test(el?.tagName) || el?.isContentEditable;

/** Rank a label against the query: prefix beats word start beats substring beats subsequence. */
function rank(label, q) {
  if (!q) return 1;
  const l = label.toLowerCase();
  if (l.startsWith(q)) return 4;
  if (l.includes(` ${q}`)) return 3;
  if (l.includes(q)) return 2;
  let i = 0;
  for (const ch of l) if (ch === q[i]) i += 1;
  return i === q.length ? 1 : 0;
}

/** Jump anywhere: views, governorates, target lists, filters, and live customer and site search. */
export default function CommandPalette() {
  const router = useRouter();
  const { meta, setFilter, reset, active: nFilters } = useFilters();
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState('');
  const [hits, setHits] = useState({ q: '', rows: [] });
  const [active, setActive] = useState(0);
  const input = useRef(null);
  const list = useRef(null);
  const pendingG = useRef(0);

  // open with ⌘K / Ctrl+K or "/", or from the search field in the header (it fires nv:palette)
  useEffect(() => {
    const onKey = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setOpen((o) => !o); return; }
      if (typing(e.target) || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === '/') { e.preventDefault(); setOpen(true); return; }
      if (e.key === 'g') { pendingG.current = Date.now(); return; }
      if (GO[e.key] && Date.now() - pendingG.current < 900) { pendingG.current = 0; router.push(GO[e.key]); }
    };
    const onOpen = (e) => { setOpen(true); if (e.detail) setQ(e.detail); };
    window.addEventListener('keydown', onKey);
    window.addEventListener('nv:palette', onOpen);
    return () => { window.removeEventListener('keydown', onKey); window.removeEventListener('nv:palette', onOpen); };
  }, [router]);

  useEffect(() => {
    if (open) { setActive(0); requestAnimationFrame(() => input.current?.focus()); } else setQ('');
  }, [open]);

  // live search, debounced; customer_ref and home_site both match
  const term = q.trim();
  useEffect(() => {
    if (!open || term.length < 2) return undefined;
    let live = true;
    const t = setTimeout(() => {
      api.get('/customers', { q: term, limit: 8, sort: 'priority' })
        .then((d) => live && setHits({ q: term, rows: d.rows }))
        .catch(() => live && setHits({ q: term, rows: [] }));
    }, 140);
    return () => { live = false; clearTimeout(t); };
  }, [term, open]);

  const groups = useMemo(() => {
    const s = term.toLowerCase();
    const pick = (items) => items.map((it) => ({ ...it, r: rank(it.label, s) })).filter((it) => it.r > 0).sort((a, b) => b.r - a.r);
    const go = (href) => () => router.push(href);
    const views = pick(TABS.map(([href, label, icon]) => ({ id: `v${href}`, label, glyph: icon, hint: `g ${Object.keys(GO).find((k) => GO[k] === href)}`, run: go(href) })));
    const govs = pick((meta?.governorates || []).map((g) => ({ id: `g${g.id}`, label: g.name, icon: 'location_on', hint: 'Open on the map', run: go(`/zones?g=${encodeURIComponent(g.id)}`) })));
    const lists = pick((meta?.presets || []).map((p) => ({ id: `l${p.id}`, label: p.name, icon: 'checklist', hint: p.action, run: go(`/customers?preset=${p.id}`) })));
    const filters = pick([
      ...(meta?.products || []).map((p) => ({ id: `fp${p.id}`, label: `Show ${p.label} only`, icon: 'filter_alt', run: () => setFilter('product', p.id) })),
      { id: 'fnew', label: 'Show new customers only', icon: 'filter_alt', run: () => setFilter('is_new', 'true') },
      ...(nFilters ? [{ id: 'fclear', label: `Clear filters (${nFilters})`, icon: 'filter_alt_off', run: reset }] : []),
    ]);
    const rows = hits.q === term && term.length >= 2 ? hits.rows : [];
    const customers = rows.filter((r) => r.customer_ref.toLowerCase().includes(s)).map((r) => ({
      id: `c${r.customer_ref}`, label: r.customer_ref, icon: 'person', hint: `${r.ville} · ${r.offer_name}`,
      score: r.global, run: go(`/customers?ref=${encodeURIComponent(r.customer_ref)}`),
    }));
    const sites = [...new Map(rows.filter((r) => r.home_site?.toLowerCase().includes(s)).map((r) => [r.home_site, r])).values()].map((r) => ({
      id: `s${r.home_site}`, label: r.home_site, icon: 'cell_tower', hint: `${r.ville}, ${r.gouvernorat}`,
      run: go(`/priorities?site=${encodeURIComponent(r.home_site)}&tab=site`),
    }));
    // an exact reference jumps straight there: customer ref or MSI token, or a site code
    const up = term.toUpperCase();
    // only a complete reference that the search has not already listed (a half-typed C-0001 is a search, not a jump)
    const listed = rows.some((r) => r.customer_ref.toUpperCase() === up);
    const jump = listed ? [] : /^C-\d{6}$/.test(up) || /^MSI_?[A-Z0-9]{20,}$/.test(up)
      ? [{ id: 'jc', label: `Open customer ${term}`, icon: 'person', hint: 'Customer card', run: go(`/customers?ref=${encodeURIComponent(/^C-/.test(up) ? up : term)}`) }]
      : /^Z\d{2}_\d{4}$/.test(up) ? [{ id: 'js', label: `Open site ${up}`, icon: 'cell_tower', hint: 'On the map', run: go(`/zones?s=${up}`) }] : [];
    const out = [
      ['Go to', jump], ['Customers', customers], ['Sites', sites], ['Views', views],
      ['Governorates', s ? govs.slice(0, 6) : []], ['Target lists', lists.slice(0, s ? 5 : 3)], ['Filters', s ? filters : []],
    ].filter(([, items]) => items.length);
    // a question goes to the assistant: first when it reads like one, otherwise offered last
    const ask = { id: 'ask', label: term ? `Ask NetVision: “${term}”` : 'Ask NetVision', icon: 'auto_awesome', hint: 'Ctrl J',
      run: () => window.dispatchEvent(new CustomEvent('nv:ask', { detail: term || null })) };
    const question = /\?$/.test(term) || term.split(/\s+/).length >= 3;
    if (question) out.unshift(['Assistant', [ask]]); else if (!s || term.length >= 3) out.push(['Assistant', [ask]]);
    // a search that matches nothing still offers the full list search
    if (term && !out.length) out.push(['Search', [{ id: 'q', label: `Customers and sites matching “${term}”`, icon: 'search', run: go(`/customers?q=${encodeURIComponent(term)}&below=0`) }]]);
    return out;
  }, [term, hits, meta, nFilters, router, setFilter, reset]);

  const flat = groups.flatMap(([, items]) => items);
  useEffect(() => { setActive(0); }, [term]);
  useEffect(() => {
    list.current?.querySelector(`[data-i="${active}"]`)?.scrollIntoView({ block: 'nearest' });
  }, [active]);

  if (!open) return null;
  const run = (it) => { setOpen(false); it.run(); };
  const onKey = (e) => {
    if (e.key === 'Escape') { e.preventDefault(); setOpen(false); }
    else if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => (a + 1) % Math.max(1, flat.length)); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => (a - 1 + flat.length) % Math.max(1, flat.length)); }
    else if (e.key === 'Enter' && flat[active]) { e.preventDefault(); run(flat[active]); }
  };
  const searching = term.length >= 2 && hits.q !== term;

  let i = -1;
  return createPortal(
    <div className="nv-backdrop nv-cmdk-back" onMouseDown={(e) => e.target === e.currentTarget && setOpen(false)}>
      <div className="nv-cmdk" role="dialog" aria-modal="true" aria-label="Go to">
        <div className="nv-cmdk-in">
          <span className="icon">search</span>
          <input ref={input} value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={onKey} placeholder="Search customers, sites, governorates, views…"
            role="combobox" aria-expanded="true" aria-controls="nv-cmdk-list" aria-activedescendant={flat[active] ? `cmdk-${flat[active].id}` : undefined} />
          {searching && <span className="nv-cmdk-spin" aria-label="Searching" />}
          <kbd className="nv-kbd">esc</kbd>
        </div>
        <div className="nv-cmdk-list" id="nv-cmdk-list" role="listbox" ref={list}>
          {groups.map(([name, items]) => (
            <div key={name} role="group" aria-label={name}>
              <div className="nv-cmdk-group">{name}</div>
              {items.map((it) => {
                i += 1;
                const idx = i;
                return (
                  <div key={it.id} id={`cmdk-${it.id}`} data-i={idx} role="option" aria-selected={idx === active}
                    className={`nv-cmdk-item${idx === active ? ' on' : ''}`} onMouseMove={() => idx !== active && setActive(idx)} onMouseDown={(e) => { e.preventDefault(); run(it); }}>
                    {it.glyph ? <Glyph name={it.glyph} size={18} /> : <span className="icon">{it.icon}</span>}
                    <span className="lbl">{it.label}</span>
                    {it.score != null && <span className="sc">{fmtScore(it.score)}</span>}
                    {it.hint && <span className="hint">{it.hint}</span>}
                  </div>
                );
              })}
            </div>
          ))}
          {!groups.length && <div className="nv-cmdk-empty">{searching ? 'Searching…' : 'Type at least two characters to search customers and sites.'}</div>}
        </div>
        <div className="nv-cmdk-foot">
          <span><kbd className="nv-kbd">↑</kbd><kbd className="nv-kbd">↓</kbd> move</span>
          <span><kbd className="nv-kbd">↵</kbd> open</span>
          <span><kbd className="nv-kbd">g</kbd> then <kbd className="nv-kbd">e</kbd><kbd className="nv-kbd">z</kbd><kbd className="nv-kbd">c</kbd><kbd className="nv-kbd">p</kbd><kbd className="nv-kbd">i</kbd><kbd className="nv-kbd">t</kbd> jump to a view</span>
        </div>
      </div>
    </div>,
    document.body,
  );
}
