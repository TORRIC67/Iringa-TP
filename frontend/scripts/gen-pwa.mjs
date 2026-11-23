// Writes public/manifest.webmanifest before every `npm run dev` / `npm run build` (see package.json).
// The app's name on the phone's home screen comes from VITE_APP_NAME - set it in the frontend's environment
// (Render: the static site's Environment; locally: frontend/.env). Default: "Smart Taka".
//   VITE_APP_NAME=Taka Pay
//   VITE_APP_SHORT_NAME=Taka Pay      (optional: the label under the icon; defaults to the name, max 12 letters)
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

// tiny .env reader so a local frontend/.env works too (real environment variables win)
function readEnvFile(name) {
  const file = join(root, name);
  if (!existsSync(file)) return {};
  const out = {};
  for (const line of readFileSync(file, "utf8").split(/\r?\n/)) {
    const m = /^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$/.exec(line);
    if (m && !line.trim().startsWith("#")) out[m[1]] = m[2].replace(/^["']|["']$/g, "");
  }
  return out;
}
const fileEnv = { ...readEnvFile(".env"), ...readEnvFile(".env.production") };
const get = (k) => (process.env[k] ?? fileEnv[k] ?? "").trim();

const name = get("VITE_APP_NAME") || "Smart Taka";
const shortName = (get("VITE_APP_SHORT_NAME") || name).slice(0, 12);

const manifest = {
  name,
  short_name: shortName,
  description: `${name} - lipa ada ya taka, angalia historia yako na uweke pesa kwenye wallet.`,
  id: "/",
  start_url: "/",
  scope: "/",
  display: "standalone",
  orientation: "portrait",
  background_color: "#EEF3F9", // light is the app's default theme (see src/cx/theme.js)
  theme_color: "#EEF3F9",
  lang: "sw",
  icons: [
    { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
    { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
    { src: "/icons/maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
  ],
};

writeFileSync(join(root, "public", "manifest.webmanifest"), JSON.stringify(manifest, null, 2) + "\n");
console.log(`[pwa] manifest.webmanifest: name="${name}", short_name="${shortName}"`);
