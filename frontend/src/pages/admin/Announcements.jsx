import { useCallback, useEffect, useState } from "react";
import { get, post } from "../../api/client";
import { useAuth } from "../../auth.jsx";
import { useI18n } from "../../useI18n";

// Admin "Toa Taarifa": send one short message to a whole zone or a single street,
// then review what has been sent. A super admin picks the zone first.
export default function Announcements() {
  const { t } = useI18n();
  const { user } = useAuth();
  const isSuperAdmin = user?.role === "super_admin";
  const [options, setOptions] = useState(null);
  const [providerId, setProviderId] = useState(""); // super admin: chosen zone
  const [history, setHistory] = useState([]);
  const [form, setForm] = useState({ message: "", ward: "" });
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState(null);

  // A regular admin always sends to their own zone, so the options arrive on the first load.
  const loadBase = useCallback(async () => {
    try {
      setOptions(await get("/announcements/options"));
    } catch (e) {
      setNote({ ok: false, text: e.message });
    }
  }, []);
  useEffect(() => { if (isSuperAdmin) loadBase(); }, [isSuperAdmin, loadBase]);

  // Once a zone is chosen (super admin) the streets + history for that zone are loaded.
  const loadZone = useCallback(async (id) => {
    const query = id ? `?provider_id=${id}` : "";
    try {
      const [o, h] = await Promise.all([
        get(`/announcements/options${query}`),
        get(`/announcements/history${query}`),
      ]);
      setOptions(o);
      setHistory(h);
      setForm({ message: "", ward: "" });
    } catch (e) {
      setNote({ ok: false, text: e.message });
    }
  }, []);
  useEffect(() => {
    if (!isSuperAdmin) loadZone("");
  }, [isSuperAdmin, loadZone]);

  function chooseZone(id) {
    setProviderId(id);
    setNote(null);
    loadZone(id);
  }

  async function send(e) {
    e.preventDefault();
    setBusy(true);
    setNote(null);
    try {
      const payload = { message: form.message, ward: form.ward || null };
      if (isSuperAdmin) payload.provider_id = Number(providerId);
      const created = await post("/announcements", payload);
      setForm({ message: "", ward: "" });
      setNote({ ok: true, text: t("announcement_sent") });
      loadZone(providerId);
      return created;
    } catch (e) {
      setNote({ ok: false, text: e.message });
    } finally {
      setBusy(false);
    }
  }

  const canSend = options?.can_send_all && (!isSuperAdmin || providerId);

  return (
    <>
      <form className="card form" onSubmit={send}>
        <h3>{t("announcement_title")}</h3>
        <p className="muted" style={{ marginTop: -8 }}>{t("announcement_admin_hint")}</p>
        <div className="grid2">
          {isSuperAdmin && (
            <label>{t("announcement_zone_label")}
              <select value={providerId} onChange={(e) => chooseZone(e.target.value)} required>
                <option value="" disabled>{t("field_zone_placeholder")}</option>
                {(options?.providers || []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            </label>
          )}
          <label>{t("announcement_target_label")}
            <select
              value={form.ward}
              onChange={(e) => setForm((f) => ({ ...f, ward: e.target.value }))}
              disabled={!canSend}
            >
              <option value="">{t("announcement_target_all")}</option>
              {(options?.wards || []).map((w) => <option key={w} value={w}>{w}</option>)}
            </select>
          </label>
        </div>
        <label>{t("announcement_message_label")}
          <textarea
            rows={4}
            value={form.message}
            onChange={(e) => setForm((f) => ({ ...f, message: e.target.value }))}
            maxLength={1000}
            disabled={!canSend}
            required
          />
        </label>
        <button className="btn" disabled={busy || !canSend || !form.message.trim()}>
          {busy ? t("saving") : t("announcement_send_btn")}
        </button>
      </form>

      {note && <p className={note.ok ? "ok" : "err"}>{note.text}</p>}

      <div className="card">
        <h3>{t("announcement_history_title")}</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>{t("th_message")}</th><th>{t("announcement_target_label")}</th>
                <th>{t("th_by")}</th><th>{t("th_when")}</th>
              </tr>
            </thead>
            <tbody>
              {history.map((a) => (
                <tr key={a.id}>
                  <td>{a.message}</td>
                  <td>
                    {a.ward
                      ? t("announcement_for_street", { ward: a.ward })
                      : a.agent_id
                        ? t("announcement_target_all_agent")
                        : t("announcement_for_all")}
                  </td>
                  <td>{a.author_name || "-"}</td>
                  <td>{new Date(a.created_at).toLocaleString()}</td>
                </tr>
              ))}
              {history.length === 0 && <tr><td colSpan={4} className="muted">{t("announcement_empty")}</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}
