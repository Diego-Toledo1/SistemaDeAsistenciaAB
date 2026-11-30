"use strict";
// Un segundo toque gastaría el código y dejaría un celular sin dueño.
(() => {
  const formulario = document.querySelector("form");
  let enviado = false;
  formulario.addEventListener("submit", (e) => {
    if (enviado) {
      e.preventDefault();
      return;
    }
    const boton = formulario.querySelector(".accion");
    enviado = true;
    boton.setAttribute("aria-disabled", "true");
    // Si el envío se quedó a medias, se puede volver a intentar.
    setTimeout(() => { enviado = false; boton.removeAttribute("aria-disabled"); }, 20000);
  });
  window.addEventListener("pageshow", (e) => { if (e.persisted) location.reload(); });
})();
