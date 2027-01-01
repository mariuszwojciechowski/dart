// Service worker: PWA oraz powłoka aplikacji w cache (T15b.2), żeby po zaniku sieci
// przeładowana strona meczu otworzyła się z ostatnią kopią.
// Nawigacja i /static/*: najpierw sieć, przy błędzie kopia z cache. /api/* nigdy z cache.
const CACHE = "dart-shell";
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", () => self.clients.claim());
// Only GET goes through the worker: proxying a large POST via respondWith(fetch(request))
// can drop the body on mobile ("network error"). Without respondWith the browser
// handles non-GET requests natively.
self.addEventListener("fetch", e => {
  if (e.request.method !== "GET") return;
  const url = new URL(e.request.url);
  if (url.origin !== location.origin || url.pathname.startsWith("/api/")) return;
  // Do cache tylko powłoka: `/` i `/static/*`. Inne nawigacje (/usage, /nick, /login…)
  // zawierają dane zalogowanego — idą zwykłym fetch, bez kopii (T17.5).
  const shell = (e.request.mode === "navigate" && url.pathname === "/") || url.pathname.startsWith("/static/");
  if (!shell) { e.respondWith(fetch(e.request)); return; }
  e.respondWith(fetch(e.request).then(response => {
    // Przekierowanie (np. /login) nie jest powłoką — nie trafia do cache.
    if (response.ok && !response.redirected) {
      const copy = response.clone();
      caches.open(CACHE).then(cache => cache.put(e.request, copy)).catch(() => {});
    }
    return response;
  }).catch(() => caches.match(e.request).then(cached => cached || Response.error())));
});
