// Guarda la app en el teléfono para que abra sin señal. Solo se ocupa de Clima.html y de sus íconos y letras:
// las demás herramientas del repositorio no pasan por acá.
const CAJA = "clima-v2";
const MIOS = ["Clima.html", "clima.webmanifest", "clima-icono-192.png", "clima-icono-512.png"];

self.addEventListener("install", e => { self.skipWaiting(); e.waitUntil(caches.open(CAJA).then(c => Promise.allSettled(MIOS.map(f => c.add(f))))); });
self.addEventListener("activate", e => e.waitUntil(caches.keys().then(L => Promise.all(L.filter(k => k.startsWith("clima-") && k !== CAJA).map(k => caches.delete(k)))).then(() => self.clients.claim())));

self.addEventListener("fetch", e => {
  const u = new URL(e.request.url), mio = u.origin === location.origin && MIOS.some(f => u.pathname.endsWith("/" + f)), letra = /^fonts\.(googleapis|gstatic)\.com$/.test(u.hostname);
  if (e.request.method !== "GET" || !(mio || letra)) return;
  const deLaRed = () => fetch(e.request).then(r => { if (r.ok || r.type === "opaque") { const copia = r.clone(); caches.open(CAJA).then(c => c.put(mio ? u.pathname : e.request, copia)); } return r; });
  // La página: primero la versión nueva, y sin señal la guardada. Las letras: primero la guardada.
  e.respondWith(mio ? deLaRed().catch(async () => (await caches.match(u.pathname)) ?? Response.error()) : caches.match(e.request).then(r => r ?? deLaRed()));
});
