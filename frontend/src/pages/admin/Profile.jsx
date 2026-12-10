import { useState } from "react";
import { Link } from "react-router-dom";
import { patch, post } from "../../api/client";
import { useAuth } from "../../auth.jsx";
import { useI18n } from "../../useI18n";

// "My account" - for every admin (regular and super).
//   Name      : anyone renames themself, no approval needed (it is written to the audit log).
//   Password  : the existing change-password page.
//   Phone     : a REGULAR admin cannot change it (it is their login name and receives their password-reset code):
//               they ask a super admin. A SUPER admin can change their own - password first, then a code that is
//               texted to the NEW number, so a typo can never lock them out.
export default function Profile() {
  const { user, refresh } = useAuth();
  const { t } = useI18n();
  const isSuper = user.role === "super_admin";

  // ---- name
  const [name, setName] = useState(user.full_name);
  const [nameNote, setNameNote] = useState(null); // {ok, text}
  const [nameBusy, setNameBusy] = useState(false);
  async function saveName(e) {
    e.preventDefault();
    setNameBusy(true); setNameNote(null);
    try {
      await patch("/admin/me", { full_name: name });
      await refresh();
      setNameNote({ ok: true, text: t("profile_saved") });
    } catch (err) {
      setNameNote({ ok: false, text: err.message });
    } finally {
      setNameBusy(false);
    }
  }

  // ---- phone (super admin only): step 1 = new number + password, step 2 = the code
  const [step, setStep] = useState(1);
  const [newPhone, setNewPhone] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [phoneNote, setPhoneNote] = useState(null);
  const [phoneBusy, setPhoneBusy] = useState(false);

  async function requestPhoneChange(e) {
    e.preventDefault();
    if (!window.confirm(t("profile_phone_confirm_ask", { from: user.phone, to: newPhone }))) return;
    setPhoneBusy(true); setPhoneNote(null);
    try {
      await post("/admin/me/phone/request", { phone: newPhone, password });
      setPassword("");
      setStep(2);
      setPhoneNote({ ok: true, text: t("profile_phone_code_sent", { phone: newPhone }) });
    } catch (err) {
      setPhoneNote({ ok: false, text: err.message });
    } finally {
      setPhoneBusy(false);
    }
  }

  async function confirmPhoneChange(e) {
    e.preventDefault();
    setPhoneBusy(true); setPhoneNote(null);
    try {
      await post("/admin/me/phone/confirm", { otp_code: code });
      await refresh();
      setStep(1); setNewPhone(""); setCode("");
      setPhoneNote({ ok: true, text: t("profile_phone_done") });
    } catch (err) {
      setPhoneNote({ ok: false, text: err.message });
      setCode("");
    } finally {
      setPhoneBusy(false);
    }
  }

  return (
    <>
      <form className="card form" onSubmit={saveName}>
        <h3>{t("profile_name_title")}</h3>
        <label>{t("profile_name_label")}
          <input value={name} onChange={(e) => setName(e.target.value)} minLength={2} maxLength={120} required />
        </label>
        <p className="muted" style={{ margin: 0 }}>{t("profile_name_hint")}</p>
        <button className="btn" disabled={nameBusy || name.trim() === user.full_name}>{nameBusy ? t("saving") : t("profile_save")}</button>
        {nameNote && <p className={nameNote.ok ? "ok" : "err"}>{nameNote.text}</p>}
      </form>

      <div className="card form">
        <h3>{t("profile_password_title")}</h3>
        <p className="muted" style={{ margin: 0 }}>{t("profile_password_hint")}</p>
        <div><Link className="btn ghost" to="/change-password" style={{ textDecoration: "none", display: "inline-block" }}>{t("change_password_link")}</Link></div>
      </div>

      {!isSuper && (
        <div className="card form">
          <h3>{t("profile_phone_title")}</h3>
          <label>{t("field_phone")}<input value={user.phone} readOnly /></label>
          <p className="muted" style={{ margin: 0 }}>{t("profile_phone_admin_hint")}</p>
        </div>
      )}

      {isSuper && step === 1 && (
        <form className="card form" onSubmit={requestPhoneChange}>
          <h3>{t("profile_phone_title")}</h3>
          <p className="muted" style={{ margin: 0 }}>{t("profile_phone_super_hint", { phone: user.phone })}</p>
          <label>{t("profile_phone_new")}
            <input type="tel" inputMode="tel" placeholder="0754123406" value={newPhone} onChange={(e) => setNewPhone(e.target.value)} required />
          </label>
          <label>{t("profile_phone_password")}
            <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
          </label>
          <button className="btn" disabled={phoneBusy}>{phoneBusy ? t("saving") : t("profile_phone_send")}</button>
          {phoneNote && <p className={phoneNote.ok ? "ok" : "err"}>{phoneNote.text}</p>}
        </form>
      )}

      {isSuper && step === 2 && (
        <form className="card form" onSubmit={confirmPhoneChange}>
          <h3>{t("profile_phone_title")}</h3>
          {phoneNote && <p className={phoneNote.ok ? "ok" : "err"}>{phoneNote.text}</p>}
          <label>{t("otp_signup_code_label")}
            <input value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))} inputMode="numeric" autoComplete="one-time-code" maxLength={6} placeholder="123456" required />
          </label>
          <div className="row">
            <button className="btn" disabled={phoneBusy || code.length !== 6}>{phoneBusy ? t("saving") : t("profile_phone_confirm")}</button>
            <button type="button" className="btn ghost" disabled={phoneBusy} onClick={() => { setStep(1); setPhoneNote(null); setCode(""); }}>{t("cancel")}</button>
          </div>
        </form>
      )}
    </>
  );
}
