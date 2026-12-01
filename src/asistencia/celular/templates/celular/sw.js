"use strict";
// Solo guarda las páginas "Sin conexión" y "No disponible" y lo que necesita para verse. Nunca
// guarda nombres, checadas ni respuestas del sistema (D-030).
const CACHE = "sin-conexion-{{ version }}";
const PAGINA = "{% url 'celular:sin_conexion' %}";
const NO_DISPONIBLE = "{% url 'celular:no_disponible' %}";
const ARCHIVOS = [PAGINA, NO_DISPONIBLE{% for a in archivos %}, "{{ a|escapejs }}"{% endfor %}];
const ESPERA_MS = 15000; // igual que en sin-conexion.js
const ESPERA_ARCHIVO_MS = 2500;
// Regla: ninguna ruta GET debe tener efectos. Al pasar por aquí, una navegación
// que viene de otro sitio lleva la cookie aunque sea SameSite=Strict.

self.addEventListener("install", (e) => {
  e.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    await cache.addAll(ARCHIVOS.map((u) => new Request(u, { cache: "reload", credentials: "omit" })));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (e) => {
  e.waitUntil((async () => {
    for (const nombre of await caches.keys()) {
      if (nombre.startsWith("sin-conexion-") && nombre !== CACHE) await caches.delete(nombre);
    }
    await self.clients.claim();
  })());
});

const guardada = async (url) => (await (await caches.open(CACHE)).match(url)) || Response.error();

async function pedir(peticion, espera) {
  const control = new AbortController();
  const limite = setTimeout(() => control.abort(), espera);
  try {
    return await fetch(peticion, { signal: control.signal });
  } finally {
    clearTimeout(limite);
  }
}

async function navegar(peticion) {
  let r;
  try {
    r = await pedir(peticion, ESPERA_MS);
  } catch {
    return guardada(PAGINA);
  }
  // Sin barra de direcciones, una página de error ajena no tendría salida. Las
  // de la aplicación llevan su CSP; un 404 sin ella es del proxy.
  const ajena = r.status >= 400 && !r.headers.has("Content-Security-Policy");
  return r.status >= 500 || ajena ? guardada(NO_DISPONIBLE) : r;
}

// Con la VPN caída la red no contesta ni rechaza: sin este límite, la página
// "Sin conexión" se quedaría en blanco esperando su propio estilo.
async function archivo(peticion, ruta) {
  const copia = await (await caches.open(CACHE)).match(ruta);
  if (!copia) return fetch(peticion);
  const control = new AbortController();
  const limite = setTimeout(() => control.abort(), ESPERA_ARCHIVO_MS);
  try {
    const r = await fetch(peticion, { signal: control.signal });
    if (!r.ok) return copia;
    // El cuerpo también cuenta: la señal puede cortarse a media descarga.
    const cuerpo = await r.arrayBuffer();
    return new Response(cuerpo, { status: r.status, headers: { "Content-Type": r.headers.get("Content-Type") || "" } });
  } catch {
    return copia;
  } finally {
    clearTimeout(limite);
  }
}

self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== self.location.origin) return;
  if (e.request.mode === "navigate") e.respondWith(navegar(e.request));
  else if (ARCHIVOS.includes(url.pathname)) e.respondWith(archivo(e.request, url.pathname));
});
