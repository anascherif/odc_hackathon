import { createContext, useCallback, useContext, useEffect, useState } from 'react';

// Light (default) or dark. _document sets data-theme before the first paint; this keeps React in step
// and gives the charts the colours of the active theme (canvas cannot read CSS).
const KEY = 'nv-theme';
const PALETTE = {
  light: { grid: 'rgba(16,24,40,.07)', tick: '#6b7079', line: 'rgba(16,24,40,.22)', ref: 'rgba(16,24,40,.5)', track: 'rgba(16,24,40,.08)', tipBg: '#ffffff', tipBorder: 'rgba(16,24,40,.15)', tipText: '#15171c' },
  dark: { grid: 'rgba(255,255,255,.05)', tick: '#7d7d7d', line: 'rgba(255,255,255,.14)', ref: 'rgba(255,255,255,.5)', track: 'rgba(255,255,255,.07)', tipBg: '#2b2b2b', tipBorder: 'rgba(255,255,255,.15)', tipText: '#f2f2f2' },
};

const Ctx = createContext({ theme: 'light', toggle: () => {}, c: PALETTE.light });

export function ThemeProvider({ children }) {
  const [theme, setTheme] = useState('light');
  useEffect(() => {
    const t = document.documentElement.dataset.theme;
    if (t === 'dark' || t === 'light') setTheme(t);
  }, []);
  const toggle = useCallback(() => setTheme((t) => {
    const next = t === 'light' ? 'dark' : 'light';
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem(KEY, next); } catch (e) { /* private mode */ }
    return next;
  }), []);
  return <Ctx.Provider value={{ theme, toggle, c: PALETTE[theme] }}>{children}</Ctx.Provider>;
}

export const useTheme = () => useContext(Ctx);

// runs in <head> before the page paints
export const THEME_BOOT = `try{var t=localStorage.getItem('${KEY}');document.documentElement.dataset.theme=(t==='dark'?'dark':'light')}catch(e){document.documentElement.dataset.theme='light'}`;
