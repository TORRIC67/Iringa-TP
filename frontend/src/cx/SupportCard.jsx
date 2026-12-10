// "Huduma kwa Wateja": call, WhatsApp or copy the customer support number.
// The number comes from the server (SUPPORT_PHONE in .env), so it can change without a rebuild.
import { useEffect, useState } from "react";
import { get } from "../api/client";
import { useI18n } from "../useI18n";
import { I } from "./Icon.jsx";
import Modal from "./Modal.jsx";

const FALLBACK = { phone: "0746293922", whatsapp: "255746293922" };

function numberToWhatsApp(phone) {
  const digits = String(phone || "").replace(/\D/g, "");
  if (digits.startsWith("0")) return `255${digits.slice(1)}`;
  return digits;
}

// Load the support number for whichever component shows it (the card, or the nav item).
export function useSupportNumber() {
  const [support, setSupport] = useState(FALLBACK);

  useEffect(() => {
    get("/brand/support")
      .then((s) => s?.phone && setSupport({ phone: s.phone, whatsapp: s.whatsapp || numberToWhatsApp(s.phone) }))
      .catch(() => { /* keep the fallback number: support must always be reachable */ });
  }, []);

  return support;
}

export function SupportModal({ onClose, onToast }) {
  const { t } = useI18n();
  const support = useSupportNumber();

  async function copy() {
    const text = support.phone;
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      // Older browsers / blocked clipboard: a hidden input fallback still copies the number.
      const area = document.createElement("textarea");
      area.value = text;
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      try { document.execCommand("copy"); } catch { /* the number is on screen either way */ }
      area.remove();
    }
    onToast?.({ ok: true, text: t("support_copied") });
  }

  return (
    <Modal title={t("support_title")} onClose={onClose}>
      <p className="cx-msg" style={{ color: "var(--muted)", fontWeight: 400 }}>{t("support_modal_hint")}</p>
      <div className="cx-support-num">
        <small>{t("support_number_label")}</small>
        <b>{support.phone}</b>
      </div>
      <div className="cx-support-actions">
        <button type="button" onClick={copy}>
          <span><I n="copy" size={19} /></span>{t("support_copy")}
        </button>
        <a href={`https://wa.me/${support.whatsapp}`} target="_blank" rel="noreferrer">
          <span><I n="whatsapp" size={19} /></span>{t("support_whatsapp")}
        </a>
        <a href={`tel:${support.phone}`}>
          <span><I n="phone" size={19} /></span>{t("support_call")}
        </a>
      </div>
    </Modal>
  );
}

export default function SupportCard({ onToast }) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);

  return (
    <>
      <button type="button" className="cx-card cx-help cx-support" onClick={() => setOpen(true)}>
        <span className="hi"><I n="help" size={22} /></span>
        <span><b>{t("support_title")}</b><small>{t("support_sub")}</small></span>
        <span className="go"><I n="arrow" size={17} /></span>
      </button>
      {open && <SupportModal onClose={() => setOpen(false)} onToast={onToast} />}
    </>
  );
}
