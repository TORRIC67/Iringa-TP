// A plain light-theme popup for the agent/admin screens (their pages do not use the .cx shell).
import { useEffect } from "react";

export default function LightModal({ title, onClose, children }) {
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => { window.removeEventListener("keydown", onKey); document.body.style.overflow = prev; };
  }, [onClose]);

  return (
    <div className="lm-back" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="lm-card" role="dialog" aria-modal="true" aria-label={title}>
        <div className="lm-head">
          <h2>{title}</h2>
          <button type="button" className="lm-x" onClick={onClose} aria-label="Close">×</button>
        </div>
        {children}
      </div>
    </div>
  );
}
