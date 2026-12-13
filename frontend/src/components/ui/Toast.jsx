import { useEffect, useState } from 'react';

export function useToast() {
  const [msg, setMsg] = useState(null);
  useEffect(() => {
    if (!msg) return undefined;
    const t = setTimeout(() => setMsg(null), 3500);
    return () => clearTimeout(t);
  }, [msg]);
  return [msg ? <div className="nv-toast" role="status"><span className="icon">check_circle</span>{msg}</div> : null, setMsg];
}
