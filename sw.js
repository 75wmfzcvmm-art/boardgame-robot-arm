// Service Worker: App-Huelle offline verfuegbar, immer zuerst aus dem Netz (frische Version).
// Verbindungen zum Laptop (WebSocket, /api) laufen nie ueber den Cache.
const CACHE = "arm-remote-v11";
const SHELL = ["./", "index.html", "css/app.css", "js/app.js", "js/conn.js", "js/board.js",
  "live.html", "css/live.css", "js/live.js", "js/vision.js", "js/analysis.js", "js/review.js", "js/editor.js", "js/vendor/chess.js", "manifest.webmanifest", "icons/icon-192.png", "icons/icon-512.png", "icons/favicon.svg", "icons/apple-touch-icon.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin || url.pathname.includes("/api/")) return;
  e.respondWith(fetch(e.request).then((r) => {
    if (r.ok) { const copy = r.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)); }
    return r;
  }).catch(() => caches.match(e.request).then((r) => r || caches.match("index.html"))));
});
