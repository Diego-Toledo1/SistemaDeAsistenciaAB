"use strict";
(() => {
  const modo = document.getElementById("modo");
  const raiz = document.documentElement;
  modo.value = raiz.dataset.modo || "auto";
  modo.addEventListener("change", () => {
    if (modo.value === "auto") delete raiz.dataset.modo; else raiz.dataset.modo = modo.value;
    try { localStorage.setItem("modo-panel", modo.value); } catch { /* sin almacenamiento */ }
  });

  // Menú lateral en pantallas angostas.
  const abrir = document.getElementById("abrir");
  const velo = document.getElementById("velo");
  // Con el menú abierto, el contenido de atrás no recibe foco ni clics.
  const columna = document.querySelector(".columna");
  const cerrar = (enfocar) => {
    columna.inert = false;
    document.body.classList.remove("abierto");
    velo.hidden = true;
    abrir.setAttribute("aria-expanded", "false");
    if (enfocar) abrir.focus();
  };
  abrir.addEventListener("click", () => {
    document.body.classList.add("abierto");
    columna.inert = true;
    velo.hidden = false;
    abrir.setAttribute("aria-expanded", "true");
    document.querySelector("#lado a")?.focus();
  });
  velo.addEventListener("click", () => cerrar(true));
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && document.body.classList.contains("abierto")) cerrar(true);
  });
  document.querySelector(".saltar").addEventListener("click", (e) => {
    e.preventDefault();
    document.getElementById("contenido").focus();
  });
})();
