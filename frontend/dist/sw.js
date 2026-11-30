// language: JavaScript, file: frontend/public/sw.js, target: Service Worker PWA v3
// Handles Cloudflare 530/502 when PC is powered OFF so Mobile Jarvis ALWAYS opens instantly!
const CACHE_NAME = "jarvis-os-v3";
const PRECACHE_URLS = ["/", "/index.html", "/manifest.json", "/icon.svg"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE_URLS)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

async function fetchWithTimeout(req, ms) {
  const ctrl = new AbortController();
  const id = setTimeout(() => ctrl.abort(), ms);
  try {
    return await fetch(req, { signal: ctrl.signal });
  } finally {
    clearTimeout(id);
  }
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);

  // Never intercept cross-origin APIs (Pollinations, OpenRouter, Groq, Telegram, Open-Meteo) or backend API/WS
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/ws/")) return;

  // Cache-First for immutable Vite hashed assets (/assets/index-XXXX.js, .css)
  if (url.pathname.startsWith("/assets/") || url.pathname === "/icon.svg" || url.pathname === "/manifest.json") {
    event.respondWith(
      caches.match(req).then(
        (cached) =>
          cached ||
          fetch(req).then((res) => {
            if (res && res.status === 200) {
              const copy = res.clone();
              caches.open(CACHE_NAME).then((c) => c.put(req, copy));
            }
            return res;
          })
      )
    );
    return;
  }

  // Navigation / HTML: Network-First with fast 3.5s timeout AND 5xx (Cloudflare 530/502) cache fallback!
  event.respondWith(
    fetchWithTimeout(req, 3500)
      .then((res) => {
        if (!res || res.status >= 500) {
          return caches.match("/index.html").then((c) => c || res);
        }
        if (res.status === 200 && res.type === "basic") {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((c) => c.put("/index.html", copy));
        }
        return res;
      })
      .catch(() => caches.match(req).then((c) => c || caches.match("/index.html")))
  );
});
