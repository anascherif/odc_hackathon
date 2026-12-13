import { useEffect } from 'react';
import { createPortal } from 'react-dom';

export default function Modal({ title, onClose, footer, children }) {
  useEffect(() => {
    const esc = (e) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', esc);
    return () => window.removeEventListener('keydown', esc);
  }, [onClose]);
  return createPortal(
    <div className="nv-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="nv-modal" role="dialog" aria-modal="true" aria-label={title}>
        <header><h2 className="mb-0">{title}</h2><button type="button" className="btn-close" aria-label="Close" onClick={onClose} /></header>
        <div className="body">{children}</div>
        {footer && <footer>{footer}</footer>}
      </div>
    </div>,
    document.body,
  );
}
