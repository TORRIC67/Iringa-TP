import { useCallback, useEffect, useState } from "react";
import FormCard from "../../components/FormCard.jsx";
import { del, get, patch, post } from "../../api/client";
import { useAuth } from "../../auth.jsx";
import { useI18n } from "../../useI18n";

// Super admin only (the backend enforces this too - a regular admin gets 403 on all of it).
export default function Admins() {
  const { t } = useI18n();
  const { user: me } = useAuth();
  const [rows, setRows] = useState([]);
  const [audit, setAudit] = useState([]);
  const [editing, setEditing] = useState(null); // {id, role, full_name, phone, origPhone, origName}
  const [providers, setProviders] = useState([]);
  const [note, setNote] = useState(null); // {ok, text}
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [admins, zones, log] = await Promise.all([get("/admin/admins"), get("/admin/providers"), get("/admin/audit-log")]);
      setRows(admins);
      setProviders(zones);
      setAudit(log);
    } catch (e) {
      setNote({ ok: false, text: e.message });
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  const adminFields = [
    { name: "full_name", labelKey: "field_full_name", required: true },
    { name: "phone", labelKey: "field_phone", type: "tel", placeholder: "0754123406", required: true },
    { name: "password", labelKey: "field_password", type: "password", required: true },
    {
      name: "provider_id", labelKey: "field_zone", type: "select", numeric: true, required: true,
      placeholder: t("field_zone_placeholder"),
      options: providers.map((p) => ({ value: p.id, label: p.name })),
    },
  ];

  async function act(fn, okText) {
    setBusy(true);
    setNote(null);
    try {
      await fn();
      setNote({ ok: true, text: okText });
      await load();
    } catch (e) {
      setNote({ ok: false, text: e.message });
    } finally {
      setBusy(false);
    }
  }

  const remove = (a) =>
    window.confirm(t("confirm_remove_admin", { name: a.full_name })) &&
    act(() => del(`/admin/admins/${a.id}`), t("admin_removed_notice", { name: a.full_name }));
  // A phone number is the login name, so a typo would lock the person out: always show a confirmation first.
  async function saveEdit(e) {
    e.preventDefault();
    const body = {};
    if (editing.full_name.trim() !== editing.origName) body.full_name = editing.full_name.trim();
    if (editing.canEditPhone && editing.phone.trim() !== editing.origPhone) body.phone = editing.phone.trim();
    if (!Object.keys(body).length) return setEditing(null);
    if (body.phone && !window.confirm(t("confirm_change_phone", { name: editing.origName, from: editing.origPhone, to: body.phone }))) return;
    await act(() => patch(`/admin/admins/${editing.id}`, body), t("admin_updated_notice", { name: editing.full_name }));
    setEditing(null);
  }
  const startEdit = (a) => setEditing({
    id: a.id, full_name: a.full_name, phone: a.phone, origName: a.full_name, origPhone: a.phone,
    canEditPhone: a.role === "admin", // another super admin's (or your own) number is changed by THEM, with an SMS code
  });
  const restore = (a) => act(() => post(`/admin/admins/${a.id}/reactivate`), t("admin_restored_notice", { name: a.full_name }));

  return (
    <>
      <FormCard
        title={t("admins_add_title")}
        hint={t("admins_add_hint")}
        fields={adminFields}
        submitLabel={t("admins_add_submit")}
        onSubmit={async (v) => {
          const created = await post("/admin/admins", v);
          await load();
          return t("admins_add_success", { name: created.full_name });
        }}
      />

      {note && <p className={note.ok ? "ok" : "err"}>{note.text}</p>}

      {editing && (
        <form className="card form" onSubmit={saveEdit}>
          <h3>{t("admin_edit_title", { name: editing.origName })}</h3>
          <label>{t("field_full_name")}
            <input value={editing.full_name} onChange={(e) => setEditing({ ...editing, full_name: e.target.value })} minLength={2} maxLength={120} required />
          </label>
          <label>{t("field_phone")}
            <input value={editing.phone} type="tel" inputMode="tel" disabled={!editing.canEditPhone}
                   onChange={(e) => setEditing({ ...editing, phone: e.target.value })} required />
          </label>
          {!editing.canEditPhone && <p className="muted" style={{ margin: 0 }}>{t("admin_edit_phone_locked")}</p>}
          <div className="row">
            <button className="btn" disabled={busy}>{busy ? t("saving") : t("admin_edit_save")}</button>
            <button type="button" className="btn ghost" disabled={busy} onClick={() => setEditing(null)}>{t("cancel")}</button>
          </div>
        </form>
      )}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>{t("th_name")}</th><th>{t("th_phone")}</th><th>{t("th_role")}</th><th>{t("th_zone")}</th>
              <th>{t("th_status")}</th><th>{t("th_actions")}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((a) => (
              <tr key={a.id} style={a.is_active ? undefined : { opacity: 0.55 }}>
                <td>{a.full_name}</td>
                <td>{a.phone}</td>
                <td><span className={`badge ${a.role === "super_admin" ? "paid" : "registered"}`}>{t(a.role === "super_admin" ? "role_super_admin" : "role_admin")}</span></td>
                <td>{a.provider_name || "-"}</td>
                <td>{a.is_active ? <span className="badge paid">OK</span> : <span className="badge">{t("removed_badge")}</span>}</td>
                <td>
                  <button className="btn ghost" style={{ marginRight: 6 }} disabled={busy} onClick={() => startEdit(a)}>{t("admin_edit_btn")}</button>
                  {/* A super admin can never be removed from here (nobody could get back in) */}
                  {a.role === "admin" && (a.is_active ? (
                    <button className="btn ghost" style={{ color: "var(--red)", borderColor: "var(--red)" }}
                            disabled={busy} onClick={() => remove(a)}>{t("remove_btn")}</button>
                  ) : (
                    <button className="btn ghost" disabled={busy} onClick={() => restore(a)}>{t("reactivate_btn")}</button>
                  ))}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <h3 style={{ marginTop: 28 }}>{t("audit_title")}</h3>
      <div className="table-wrap">
        <table>
          <thead><tr><th>{t("th_when")}</th><th>{t("th_by")}</th><th>{t("th_for")}</th><th>{t("th_action")}</th><th>{t("th_detail")}</th></tr></thead>
          <tbody>
            {audit.map((l) => (
              <tr key={l.id}>
                <td>{new Date(l.created_at).toLocaleString()}</td>
                <td>{l.actor_name || "-"}</td>
                <td>{l.target_name || "-"}</td>
                <td>{t(`audit_${l.action}`) === `audit_${l.action}` ? l.action : t(`audit_${l.action}`)}</td>
                <td>{l.detail}</td>
              </tr>
            ))}
            {audit.length === 0 && <tr><td colSpan={5} className="muted">{t("audit_empty")}</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  );
}
