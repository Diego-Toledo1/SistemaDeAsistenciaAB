"use strict";
(() => {
  // El mismo límite que la navegación (sw.js): lo que aquí alcanza a contestar, allá también.
  const ESPERA_MS = 15000;
  const boton = document.querySelector(".accion");
  const estado = document.getElementById("estado");
  const etiqueta = boton.textContent;
  let comprobando = false;

  // Que haya señal no basta: la VPN puede tardar. Se entra cuando el servidor contesta.
  async function comprobar() {
    if (comprobando) return;
    comprobando = true;
    const control = new AbortController();
    const limite = setTimeout(() => control.abort(), ESPERA_MS);
    try {
      const r = await fetch(boton.dataset.inicio, { cache: "no-store", credentials: "same-origin", signal: control.signal });
      // Una respuesta de la aplicación (lleva su CSP, como mira sw.js) ya es
      // conexión, aunque no sea 2xx: por ejemplo el aviso de celular suspendido.
      if (r.ok || (r.status < 500 && r.headers.has("Content-Security-Policy"))) {
        location.assign(boton.dataset.inicio);
        return;
      }
    } catch { /* todavía no */ } finally {
      clearTimeout(limite);
      comprobando = false;
    }
    boton.textContent = etiqueta;
    boton.removeAttribute("aria-disabled");
    if (estado.textContent) estado.textContent = "Todavía no hay conexión.";
  }

  // Tocar varias veces no reinicia la comprobación en curso.
  boton.addEventListener("click", () => {
    boton.textContent = "Comprobando…";
    boton.setAttribute("aria-disabled", "true");
    estado.textContent = "Comprobando…";
    comprobar();
  });
  window.addEventListener("online", comprobar);
  setInterval(comprobar, 10000);
})();
