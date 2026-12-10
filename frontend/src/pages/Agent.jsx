import { useCallback, useEffect, useState } from "react";
import { LayoutDashboard, Users, UserPlus, Banknote, BadgeCheck } from "lucide-react";
import AdminLayout from "../components/AdminLayout.jsx";
import LightModal from "../components/LightModal.jsx";
import OtpVerify from "../components/OtpVerify.jsx";
import { get, post } from "../api/client";
import { useI18n } from "../useI18n";

export default function Agent() {
  const { t } = useI18n();
  const [tab, setTab] = useState("overview");
  const [wards, setWards] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [cash, setCash] = useState(null); // my cash ledger: collected / owed / remitted
  const [claims, setClaims] = useState([]); // resident cash claims waiting for my confirmation
  const [announceOptions, setAnnounceOptions] = useState(null);
  const [error, setError] = useState("");
  const [form, setForm] = useState({
    full_name: "", phone: "", password: "", ward: "", address: "",
    house_number: "", caretaker_name: "", caretaker_phone: "", latitude: "", longitude: "",
  });
  const [note, setNote] = useState(null);
  const [busy, setBusy] = useState(false);
  const [cashBusy, setCashBusy] = useState(null); // customer id whose cash is being recorded
  const [claimBusy, setClaimBusy] = useState(null); // claim id being confirmed/rejected
  const [verify, setVerify] = useState(null); // {phone, otp_sent, otp_error, name} while the OTP is pending
  const [announceOpen, setAnnounceOpen] = useState(false);
  const [announceForm, setAnnounceForm] = useState({ message: "", ward: "" });
  const [announceBusy, setAnnounceBusy] = useState(false);
  const [announceNote, setAnnounceNote] = useState(null);

  const load = useCallback(async () => {
    try {
      const [w, c, s] = await Promise.all([
        get("/agent/my-wards"),
        get("/agent/customers"),
        get("/agent/cash-summary"),
      ]);
      setWards(w.wards);
      setCustomers(c);
      setCash(s);
      setForm((f) => ({ ...f, ward: f.ward || w.wards[0] || "" }));
    } catch (e) {
      setError(e.message);
    }
    // The new extras must never stop the main dashboard from loading.
    const [cl, ao] = await Promise.allSettled([
      get("/agent/cash-claims"),
      get("/announcements/options"),
    ]);
    setClaims(cl.status === "fulfilled" ? cl.value : []);
    setAnnounceOptions(ao.status === "fulfilled" ? ao.value : null);
  }, []);
  useEffect(() => { load(); }, [load]);

  function set(k, v) { setForm((f) => ({ ...f, [k]: v })); }

  function useMyLocation() {
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition((pos) => {
      set("latitude", pos.coords.latitude.toFixed(6));
      set("longitude", pos.coords.longitude.toFixed(6));
    });
  }

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setNote(null);
    try {
      const c = await post("/agent/customers", {
        ...form, latitude: Number(form.latitude), longitude: Number(form.longitude),
      });
      // Registered, but the customer only counts once the OTP texted to them is entered
      setVerify({ phone: c.phone, otp_sent: c.otp_sent, otp_error: c.otp_error, name: form.full_name });
      load();
    } catch (err) {
      setNote({ ok: false, text: err.message });
    } finally {
      setBusy(false);
    }
  }

  const STATUS_LABEL = { registered: t("status_registered"), billed: t("status_billed"), paid: t("status_paid") };
  const tzs = (n) => Number(n || 0).toLocaleString();

  // Received the monthly fee in physical cash -> customer becomes Paid at once,
  // and the amount joins my unremitted debt until the admin records the hand-over.
  async function collectCash(c) {
    if (!window.confirm(t("agent_confirm_cash", { name: c.full_name, amount: tzs(c.effective_fee_tzs) }))) return;
    setCashBusy(c.id);
    setNote(null);
    try {
      const p = await post(`/agent/customers/${c.id}/collect-cash`, {});
      setNote({ ok: true, text: t("agent_cash_collected_notice", { name: c.full_name, amount: tzs(p.amount) }) });
      await load();
    } catch (e) {
      setNote({ ok: false, text: e.message });
    } finally {
      setCashBusy(null);
    }
  }

  function openAnnounce() {
    setAnnounceNote(null);
    setAnnounceForm({ message: "", ward: "" });
    setAnnounceOpen(true);
  }

  async function sendAnnouncement(e) {
    e.preventDefault();
    setAnnounceBusy(true);
    setAnnounceNote(null);
    try {
      await post("/announcements", { message: announceForm.message, ward: announceForm.ward || null });
      setAnnounceOpen(false);
      setAnnounceForm({ message: "", ward: "" });
      setNote({ ok: true, text: t("announcement_sent") });
    } catch (err) {
      setAnnounceNote({ ok: false, text: err.message });
    } finally {
      setAnnounceBusy(false);
    }
  }

  async function confirmClaim(cl) {
    if (!window.confirm(t("agent_claim_confirm_ask", { name: cl.customer_name, amount: tzs(cl.amount) }))) return;
    setClaimBusy(cl.id);
    setNote(null);
    try {
      await post(`/agent/cash-claims/${cl.id}/confirm`, {});
      setNote({ ok: true, text: t("agent_claim_confirmed_notice", { name: cl.customer_name, amount: tzs(cl.amount) }) });
      await load();
    } catch (e) {
      setNote({ ok: false, text: e.message });
    } finally {
      setClaimBusy(null);
    }
  }

  async function rejectClaim(cl) {
    if (!window.confirm(t("agent_claim_reject_ask", { name: cl.customer_name, amount: tzs(cl.amount) }))) return;
    setClaimBusy(cl.id);
    setNote(null);
    try {
      await post(`/agent/cash-claims/${cl.id}/reject`, {});
      setNote({ ok: true, text: t("agent_claim_rejected_notice", { name: cl.customer_name }) });
      await load();
    } catch (e) {
      setNote({ ok: false, text: e.message });
    } finally {
      setClaimBusy(null);
    }
  }

  const navItems = [
    { id: "overview", label: t("agent_tab_overview"), icon: <LayoutDashboard size={18} />, active: tab === "overview", onClick: () => setTab("overview") },
    { id: "cash", label: t("agent_tab_cash"), icon: <Banknote size={18} />, active: tab === "cash", onClick: () => setTab("cash") },
    { id: "claims", label: t("agent_tab_claims"), icon: <BadgeCheck size={18} />, active: tab === "claims", onClick: () => setTab("claims") },
    { id: "register", label: t("agent_tab_register"), icon: <UserPlus size={18} />, active: tab === "register", onClick: () => setTab("register") },
    { id: "customers", label: t("agent_tab_customers"), icon: <Users size={18} />, active: tab === "customers", onClick: () => setTab("customers") },
  ];

  return (
    <AdminLayout items={navItems}>
      {error && <p className="err">{error}</p>}
      {note && tab !== "register" && <p className={note.ok ? "ok" : "err"}>{note.text}</p>}

      {tab === "overview" && (
        <div className="card">
          <div className="announce-card-head">
            <div>
              <h2>{t("agent_dashboard_title")}</h2>
              <p className="muted">{t("agent_wards_label")}: <b>{wards.join(", ") || "-"}</b></p>
              <p className="muted">{t("agent_hint")}</p>
            </div>
            <button type="button" className="btn announce-btn" onClick={openAnnounce} disabled={wards.length === 0}>
              {t("announce_open_btn")}
            </button>
          </div>
        </div>
      )}

      {tab === "cash" && (
        <div className="card">
          <h3>{t("agent_cash_title")}</h3>
          {cash ? (
            <>
              <div className="stats" style={{ marginBottom: 8 }}>
                <div className="stat"><b>{cash.cash_customers}</b><span>{t("agent_cash_customers_label")}</span></div>
                <div className="stat"><b>{tzs(cash.cash_collected_tzs)}</b><span>{t("agent_cash_collected_label")}</span></div>
                <div className="stat"><b style={cash.cash_unremitted_tzs > 0 ? { color: "var(--red)" } : undefined}>{tzs(cash.cash_unremitted_tzs)}</b><span>{t("agent_cash_unremitted_label")}</span></div>
                <div className="stat"><b>{tzs(cash.cash_remitted_tzs)}</b><span>{t("agent_cash_remitted_label")}</span></div>
              </div>
              <p className="muted" style={{ margin: 0 }}>{t("agent_cash_hint")}</p>
            </>
          ) : <p className="muted">{t("loading")}</p>}
        </div>
      )}

      {tab === "claims" && (
        <div className="card">
          <h3>{t("agent_claims_title")}</h3>
          <p className="muted" style={{ marginTop: -6 }}>{t("agent_claims_hint")}</p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>{t("th_customer")}</th><th>{t("th_period")}</th><th>{t("th_amount")}</th>
                  <th>{t("th_date")}</th><th>{t("th_actions")}</th>
                </tr>
              </thead>
              <tbody>
                {claims.map((cl) => (
                  <tr key={cl.id}>
                    <td>{cl.customer_name}<br /><small className="muted">{cl.phone} · {cl.ward}</small></td>
                    <td>{cl.billing_period}</td>
                    <td>TZS {tzs(cl.amount)}</td>
                    <td>{new Date(cl.created_at).toLocaleString()}</td>
                    <td>
                      <div className="claim-actions">
                        <button className="btn" disabled={claimBusy !== null} onClick={() => confirmClaim(cl)}>
                          {claimBusy === cl.id ? t("saving") : t("agent_claim_confirm_btn")}
                        </button>
                        <button className="btn ghost" style={{ color: "var(--red)", borderColor: "var(--red)" }} disabled={claimBusy !== null} onClick={() => rejectClaim(cl)}>
                          {t("agent_claim_reject_btn")}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
                {claims.length === 0 && <tr><td colSpan={5} className="muted">{t("agent_claims_empty")}</td></tr>}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "register" && (
        <>
          {verify && (
            <div className="card form">
              <OtpVerify
                phone={verify.phone}
                otpSent={verify.otp_sent}
                otpError={verify.otp_error}
                onVerified={() => {
                  setNote({ ok: true, text: t("agent_register_success", { name: verify.name }) });
                  setForm({
                    full_name: "", phone: "", password: "", ward: wards[0] || "", address: "",
                    house_number: "", caretaker_name: "", caretaker_phone: "", latitude: "", longitude: "",
                  });
                  setVerify(null);
                  load();
                }}
                onCancel={() => setVerify(null)}
              />
            </div>
          )}

          {!verify && <form className="card form" onSubmit={submit}>
            <h3>{t("agent_register_title")}</h3>
            <div className="grid2">
              <label>{t("field_customer_name")}<input value={form.full_name} onChange={(e) => set("full_name", e.target.value)} required /></label>
              <label>{t("field_phone")}<input type="tel" placeholder="0754123406" value={form.phone} onChange={(e) => set("phone", e.target.value)} required /></label>
              <label>{t("field_password")}<input type="password" value={form.password} onChange={(e) => set("password", e.target.value)} minLength={8} required /></label>
              <label>{t("field_ward")}
                <select value={form.ward} onChange={(e) => set("ward", e.target.value)} required>
                  {wards.map((w) => <option key={w} value={w}>{w}</option>)}
                </select>
              </label>
              <label>{t("field_address")}<input value={form.address} onChange={(e) => set("address", e.target.value)} /></label>
              <label>{t("field_house_number")}<input placeholder="K-12 / 45B" value={form.house_number} onChange={(e) => set("house_number", e.target.value)} required /></label>
              <label>{t("field_caretaker_name")}<input value={form.caretaker_name} onChange={(e) => set("caretaker_name", e.target.value)} /></label>
              <label>{t("field_caretaker_phone")}<input type="tel" placeholder="0754123406" value={form.caretaker_phone} onChange={(e) => set("caretaker_phone", e.target.value)} /></label>
              <label>{t("field_latitude")}<input type="number" step="any" value={form.latitude} onChange={(e) => set("latitude", e.target.value)} required /></label>
              <label>{t("field_longitude")}<input type="number" step="any" value={form.longitude} onChange={(e) => set("longitude", e.target.value)} required /></label>
            </div>
            <div className="row">
              <button className="btn" disabled={busy || wards.length === 0}>{busy ? t("saving") : t("agent_register_submit")}</button>
              <button type="button" className="btn ghost" onClick={useMyLocation}>{t("use_my_location")}</button>
            </div>
            {note && <p className={note.ok ? "ok" : "err"}>{note.text}</p>}
          </form>}
          {verify && note && <p className={note.ok ? "ok" : "err"}>{note.text}</p>}
        </>
      )}

      {tab === "customers" && (
        <>
        <h2>{t("agent_tab_customers")}</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>{t("th_name")}</th><th>{t("th_phone")}</th><th>{t("th_ward")}</th><th>{t("th_status")}</th><th>{t("th_actions")}</th></tr>
            </thead>
            <tbody>
              {customers.map((c) => (
                <tr key={c.id}>
                  <td>{c.full_name}</td>
                  <td>{c.phone}</td>
                  <td>{c.ward}</td>
                  <td>
                    <span className={`badge ${c.payment_status}`}>{STATUS_LABEL[c.payment_status]}</span>
                    {c.payment_status !== "paid" && <span className="badge bin" style={{ marginLeft: 6 }}>{t("badge_unpaid")}</span>}
                    {c.phone_verified === false && <span className="badge" style={{ marginLeft: 6, background: "#fef3c7", color: "#92400e" }}>{t("badge_unverified")}</span>}
                  </td>
                  <td>
                    {c.payment_status !== "paid" && c.is_active !== false && c.phone_verified !== false && (
                      <button className="btn ghost" disabled={cashBusy !== null} onClick={() => collectCash(c)}>
                        {cashBusy === c.id ? t("saving") : t("agent_mark_paid_btn")}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {customers.length === 0 && <tr><td colSpan={5} className="muted">{t("agent_no_customers")}</td></tr>}
            </tbody>
          </table>
        </div>
        </>
      )}

      {announceOpen && (
        <LightModal title={t("announcement_title")} onClose={() => setAnnounceOpen(false)}>
          <form className="form" onSubmit={sendAnnouncement}>
            <p className="muted" style={{ margin: 0 }}>{t("announcement_agent_hint")}</p>
            <label>{t("announcement_target_label")}
              <select value={announceForm.ward} onChange={(e) => setAnnounceForm((f) => ({ ...f, ward: e.target.value }))}>
                <option value="">{t("announcement_target_all_agent")}</option>
                {(announceOptions?.wards || []).map((w) => <option key={w} value={w}>{w}</option>)}
              </select>
            </label>
            <label>{t("announcement_message_label")}
              <textarea
                rows={4}
                value={announceForm.message}
                onChange={(e) => setAnnounceForm((f) => ({ ...f, message: e.target.value }))}
                maxLength={1000}
                placeholder={t("announcement_message_label")}
                required
              />
            </label>
            {announceNote && <p className={announceNote.ok ? "ok" : "err"}>{announceNote.text}</p>}
            <div className="row" style={{ margin: 0 }}>
              <button className="btn" disabled={announceBusy || !announceForm.message.trim()}>
                {announceBusy ? t("saving") : t("announcement_send_btn")}
              </button>
              <button type="button" className="btn ghost" onClick={() => setAnnounceOpen(false)}>{t("cancel")}</button>
            </div>
          </form>
        </LightModal>
      )}
    </AdminLayout>
  );
}
