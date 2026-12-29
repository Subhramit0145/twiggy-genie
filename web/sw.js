// Only public, immutable-by-user shell files are eligible. API, MCP, health,
// streams and every mutation go directly to the server.
const CACHE = "twiggy-shell-v1";
const files = new Set(["/", "/app.js", "/style.css", "/fonts/dm.ttf"]);

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    await Promise.all([...files].map(async (path) => {
      const response = await fetch(path, { cache: "no-store" });
      if (response.status !== 200 || response.headers.get("X-Twiggy-Shell") !== "1") {
        throw new Error("Shell not ready");
      }
      await cache.put(path, response);
    }));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin ||
      url.search || !files.has(url.pathname) || request.headers.has("Authorization")) return;
  event.respondWith((async () => {
    const cache = await caches.open(CACHE);
    const saved = await cache.match(url.pathname);
    if (!saved) return fetch(request);
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 2500);
    try {
      const response = await fetch(request, { signal: controller.signal });
      if (response.status >= 500 || (response.ok && !response.headers.has("X-Twiggy-Shell"))) {
        return saved;
      }
      if (response.status === 200) await cache.put(url.pathname, response.clone());
      return response;
    } catch {
      return saved;
    } finally {
      clearTimeout(timer);
    }
  })());
});
