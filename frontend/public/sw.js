/* Service worker: makes the site installable and gives a friendly page when there is no network.
 *
 * It is deliberately tiny and safe for a payments app:
 *   - it NEVER touches requests to the API (those go to another address) or any non-GET request
 *   - it NEVER stores pages or data - only the fixed build files under /assets/ (their names change on every
 *     release, so a cached copy can never be out of date) and the offline page
 *   - page loads always try the network first, so a new release is picked up straight away
 * If you change this file, raise VERSION so old caches are removed. */
const VERSION = "v1";
const CACHE = `static-${VERSION}`;
const OFFLINE_URL = "/offline.html";

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll([OFFLINE_URL, "/icons/icon-192.png"])));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return; // the API and fonts: not ours to cache

  // opening a page: network first, the offline page only if the network is down
  if (req.mode === "navigate") {
    event.respondWith(fetch(req).catch(() => caches.match(OFFLINE_URL)));
    return;
  }

  // the build's own files (hashed names): cache first
  if (url.pathname.startsWith("/assets/")) {
    event.respondWith(
      caches.open(CACHE).then(async (cache) => {
        const hit = await cache.match(req);
        if (hit) return hit;
        const res = await fetch(req);
        if (res.ok) cache.put(req, res.clone());
        return res;
      })
    );
  }
});
