"use strict";
// Un segundo clic enviaría dos veces el mismo código (el segundo saldría como
// incorrecto y gastaría un intento). Mientras se envía, el botón queda desactivado.
(() => {
  for (const formulario of document.querySelectorAll("form")) {
    let enviado = false;
    formulario.addEventListener("submit", (e) => {
      if (enviado) {
        e.preventDefault();
        return;
      }
      enviado = true;
      const botones = formulario.querySelectorAll("[type=submit]");
      for (const b of botones) b.setAttribute("aria-disabled", "true");
      // Si el envío se quedó a medias, se puede volver a intentar.
      setTimeout(() => {
        enviado = false;
        for (const b of botones) b.removeAttribute("aria-disabled");
      }, 20000);
    });
  }
  window.addEventListener("pageshow", (e) => { if (e.persisted) location.reload(); });
})();
