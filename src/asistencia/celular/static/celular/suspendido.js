"use strict";
(() => {
  // Sin botones (D-127): cuando lo reactiven, la pantalla vuelve sola al inicio.
  const ESPERA_MS = 15000;
  const inicio = document.querySelector("main").dataset.inicio;
  let comprobando = false;

  async function comprobar() {
    if (comprobando || document.hidden) return;
    comprobando = true;
    const control = new AbortController();
    const limite = setTimeout(() => control.abort(), ESPERA_MS);
    try {
      const r = await fetch(inicio, { cache: "no-store", credentials: "same-origin", signal: control.signal });
      if (r.ok) location.assign(inicio);
    } catch { /* sin señal: se intenta en la siguiente vuelta */ } finally {
      clearTimeout(limite);
      comprobando = false;
    }
  }

  setInterval(comprobar, 30000);
  document.addEventListener("visibilitychange", comprobar);
})();
