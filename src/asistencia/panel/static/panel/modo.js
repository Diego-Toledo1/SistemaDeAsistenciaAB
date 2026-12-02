// Se carga en <head>, antes de pintar: aplica el modo guardado (automático,
// claro u oscuro). Si el navegador no deja guardar, queda en automático.
(function () {
  "use strict";
  var modo = "auto";
  try { modo = localStorage.getItem("modo-panel") || "auto"; } catch (e) { /* sin almacenamiento */ }
  if (modo === "claro" || modo === "oscuro") document.documentElement.dataset.modo = modo;
})();
