// "Matangazo": messages sent by the zone admin or the field agent for this customer's street.
// They are written by the existing announcement endpoints; this card only reads them.
import { useEffect, useState } from "react";
import { get } from "../api/client";
import { useI18n } from "../useI18n";
import { I } from "./Icon.jsx";

export default function AnnouncementsCard() {
  const { t, lang } = useI18n();
  const [rows, setRows] = useState(null);

  useEffect(() => {
    get("/announcements/mine").then(setRows).catch(() => setRows([]));
  }, []);

  // Nothing to show: keep the dashboard uncluttered.
  if (rows && rows.length === 0) return null;

  return (
    <section className="cx-card cx-announce">
      <div className="cx-ann-head">
        <span className="cx-ann-ic"><I n="megaphone" size={20} /></span>
        <div>
          <div className="cx-eyebrow">{t("announcement_resident_eyebrow")}</div>
          <h2>{t("announcement_resident_title")}</h2>
        </div>
      </div>
      {!rows && <p className="cx-msg">{t("loading")}</p>}
      {rows && (
        <ul className="cx-ann-list">
          {rows.map((a) => (
            <li key={a.id}>
              <span className="cx-ann-dot" />
              <div>
                <p>{a.message}</p>
                <small>
                  {a.author_name ? t("announcement_resident_from", { name: a.author_name }) : ""}
                  {a.author_name ? " · " : ""}
                  {new Date(a.created_at).toLocaleString(lang)}
                </small>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
