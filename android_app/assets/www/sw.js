// language: JavaScript, file: frontend/public/sw.js
// Pass-through Service Worker (clears stale caches so Zero-Reinstall OTA ALWAYS loads newest bundle!)
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.map((k) => caches.delete(k)))).then(() => self.clients.claim())
  );
});
