import { t } from "../i18n";

// src/api/client.js - the ONE place that talks to the backend.
// Adds the login token to every request and turns errors into readable messages.

// Where the backend lives. When VITE_API_URL is set (a hosted site) that is used. Otherwise (local development)
// the backend is assumed to be on the SAME machine the page was opened from, port 8000: opened as
// localhost:5173 -> localhost:8000, opened from a phone as 192.168.x.x:5173 -> 192.168.x.x:8000.
// So the same running app works on the PC and on a phone, on any network, with no settings to change.
export const API = import.meta.env.VITE_API_URL || `${window.location.protocol}//${window.location.hostname}:8000`;

export const getToken = () => localStorage.getItem("token");
export const setToken = (t) => (t ? localStorage.setItem("token", t) : localStorage.removeItem("token"));

// ---- user-friendly errors -------------------------------------------------------------
// End-users never see raw server/network text ("Server haipatikani...", stack traces, ...).
// They get one calm message plus a reference code; the REAL detail goes to the console for
// developers. Business messages (4xx: "already paid", wrong password, ...) are written for
// users on purpose, so those pass through unchanged.
//   network unreachable -> ERR_CONN_01
//   server error 5xx    -> ERR_500 / ERR_502 / ERR_503 / ERR_504 ... (the actual status)
//   other/unknown       -> ERR_<status>
function apiError(path, status, rawDetail) {
  console.error(`[Iringa TP] ${path} failed (${status || "network"}):`, rawDetail);
  const code = status ? `ERR_${status}` : "ERR_CONN_01";
  const err = new Error(`${t("err_try_again")} (${code})`);
  err.status = status; // 409 = already paid, 403 = not allowed ...
  err.code = code;
  err.raw = rawDetail; // the untouched server answer, for debugging
  return err;
}

// Turns a non-ok response into the error the UI shows. `detail` may be text or FastAPI's
// validation list. 4xx details are user-facing business messages and are kept as they are.
function responseError(path, res, data) {
  let msg = data.detail;
  if (Array.isArray(msg)) msg = msg.map((d) => `${(d.loc || []).slice(1).join(".")}: ${String(d.msg).replace(/^Value error,\s*/, "")}`).join("; ");
  else if (msg && typeof msg === "object") msg = JSON.stringify(msg);
  if (res.status === 401 && getToken()) window.dispatchEvent(new Event("auth-expired")); // token expired -> logout
  if (res.status >= 500 || !msg) return apiError(path, res.status, msg || data); // server fault / no readable detail -> mask
  console.warn(`[Iringa TP] ${path} (${res.status}):`, msg);
  const err = new Error(msg);
  err.status = res.status;
  return err;
}

export async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  // JSON bodies get a JSON header. The login form (URLSearchParams) sets its own.
  // (FormData uploads set their own multipart header, so they are left alone too.)
  if (options.body && !(options.body instanceof URLSearchParams) && !(options.body instanceof FormData)) headers["Content-Type"] = "application/json";

  let res;
  try {
    res = await fetch(`${API}${path}`, { ...options, headers });
  } catch (e) {
    throw apiError(path, 0, e); // offline / server down / CORS - never show the raw TypeError
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw responseError(path, res, data);
  return data;
}

export const get = (path) => request(path);
export const post = (path, body) => request(path, { method: "POST", body: JSON.stringify(body ?? {}) });
export const patch = (path, body) => request(path, { method: "PATCH", body: JSON.stringify(body ?? {}) });
export const del = (path) => request(path, { method: "DELETE" });

// For binary responses (PDF receipts). Triggers a real browser download using the
// filename the server suggests (Content-Disposition), same auth as every other call.
export async function downloadFile(path, fallbackName = "download") {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let res;
  try {
    res = await fetch(`${API}${path}`, { headers });
  } catch (e) {
    throw apiError(path, 0, e);
  }
  if (!res.ok) throw responseError(path, res, await res.json().catch(() => ({})));
  const disposition = res.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/);
  const filename = match ? match[1] : fallbackName;
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

// Opens a protected file (e.g. an uploaded bank receipt) in a new tab. A plain link cannot carry
// the login token, so the file is fetched with it and shown from a temporary local address.
export async function openFileInNewTab(path) {
  const win = window.open("", "_blank"); // opened first, inside the click, or the browser blocks it
  try {
    const headers = {};
    const token = getToken();
    if (token) headers.Authorization = `Bearer ${token}`;
    let res;
    try {
      res = await fetch(`${API}${path}`, { headers });
    } catch (e) {
      throw apiError(path, 0, e);
    }
    if (!res.ok) throw responseError(path, res, await res.json().catch(() => ({})));
    const url = URL.createObjectURL(await res.blob());
    if (win) win.location.href = url;
    else window.open(url, "_blank");
    setTimeout(() => URL.revokeObjectURL(url), 5 * 60 * 1000);
  } catch (e) {
    if (win) win.close();
    throw e;
  }
}
