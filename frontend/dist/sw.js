// language: JavaScript, file: frontend/public/sw.js
// Pass-through Service Worker v31-APEX (purges stale caches on every mobile load!)
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.map((k) => caches.delete(k)))).then(() => self.clients.claim())
  );
});
