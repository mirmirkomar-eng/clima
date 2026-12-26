// Guarda la app en el teléfono para que abra sin señal.
const CAJA = "clima-1", MIOS = ["./", "manifest.webmanifest", "iconos/192.png", "iconos/512.png"].map(f => new URL(f, self.location).href);

self.addEventListener("install", e => { self.skipWaiting(); e.waitUntil(caches.open(CAJA).then(c => Promise.allSettled(MIOS.map(f => c.add(f))))); });
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(L => Promise.all(L.filter(k => k.startsWith("clima-") && k !== CAJA).map(k => caches.delete(k)))).then(() => self.clients.claim())));

self.addEventListener("fetch", e => {
  const u = new URL(e.request.url), clave = (u.origin + u.pathname).replace(/index\.html$/, ""), mio = MIOS.includes(clave), letra = /^fonts\.(googleapis|gstatic)\.com$/.test(u.hostname);
  if (e.request.method !== "GET" || !(mio || letra)) return;
  const deLaRed = () => fetch(e.request).then(r => { if (r.ok || r.type === "opaque") { const copia = r.clone(); caches.open(CAJA).then(c => c.put(mio ? clave : e.request, copia)); } return r; });
  // La página: primero la versión nueva, y sin señal la guardada. Las letras: primero la guardada.
  e.respondWith(mio ? deLaRed().catch(async () => (await caches.match(clave)) ?? Response.error()) : caches.match(e.request).then(r => r ?? deLaRed()));
});
