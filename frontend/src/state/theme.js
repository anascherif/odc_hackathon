import { createContext, useCallback, useContext, useEffect, useState } from 'react';

// Light (default) or dark. _document sets data-theme before the first paint; this keeps React in step
// and gives the charts the colours of the active theme (canvas cannot read CSS).
const KEY = 'nv-theme';
const PALETTE = {
  light: { grid: 'rgba(16,24,40,.07)', tick: '#6b7079', line: 'rgba(16,24,40,.22)', ref: 'rgba(16,24,40,.5)', faint: 'rgba(16,24,40,.18)', track: 'rgba(16,24,40,.08)', tipBg: '#ffffff', tipBorder: 'rgba(16,24,40,.15)', tipText: '#15171c', tipSub: '#4a4f58', surface: '#ffffff', title: '#4a4f58', label: '#15171c', labelOff: '#9aa0aa', shade: 'rgba(16,24,40,.04)' },
  dark: { grid: 'rgba(255,255,255,.05)', tick: '#858b97', line: 'rgba(255,255,255,.14)', ref: 'rgba(255,255,255,.55)', faint: 'rgba(255,255,255,.2)', track: 'rgba(255,255,255,.07)', tipBg: 'rgba(20,22,27,.97)', tipBorder: 'rgba(255,255,255,.12)', tipText: '#eceef2', tipSub: '#b0b5bf', surface: '#14161b', title: '#b0b5bf', label: '#d5d9e1', labelOff: '#6b7385', shade: 'rgba(255,255,255,.05)' },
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
