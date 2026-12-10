"use strict";
// Verificación antes de exportar (9b). Solo ayuda: el servidor vuelve a comprobar
// todo al confirmar. Sin este archivo la página funciona con formularios normales.
(() => {
  const caja = document.getElementById("verificacion");
  if (!caja) return;
  // Al recargar, el navegador no salta a donde iba: el recorrido se hace de nuevo.
  if ("scrollRestoration" in history) history.scrollRestoration = "manual";
  const anuncio = document.getElementById("anuncio");
  const boton = document.getElementById("boton-exportar");
  const faltantes = document.getElementById("faltantes");
  let restantes = Number(caja.dataset.restantes) || 0;
  let pendientes = Number(caja.dataset.pendientes) || 0;
  const totalPersonas = document.querySelectorAll(".persona-anomalias").length;
  let recorrido = caja.dataset.recorrido === "1";

  const decir = (texto) => { anuncio.textContent = texto; };
  const paso = (id, hecho, texto) => {
    const li = document.getElementById("paso-" + id);
    li.className = hecho ? "hecho" : "falta";
    document.getElementById("texto-" + id).textContent = texto;
  };
  const plural = (n, uno, varios) => (n === 1 ? uno : varios);

  const pintar = () => {
    paso("tiempo", restantes === 0,
      restantes === 0 ? "listo." : `faltan ${restantes} ${plural(restantes, "segundo", "segundos")}.`);
    paso("final", recorrido,
      recorrido ? "llegaste al final del reporte." : "falta bajar hasta el final del reporte.");
    if (totalPersonas) {
      paso("anomalias", pendientes === 0, pendientes === 0 ? "todas revisadas."
        : `faltan ${pendientes} de ${totalPersonas} personas por marcar como revisadas.`);
    }
    const lista = restantes === 0 && recorrido && pendientes === 0;
    const items = [];
    if (pendientes) items.push(`Marcar como revisada${plural(pendientes, "", "s")} a ${pendientes} persona${plural(pendientes, "", "s")} con anomalías.`);
    if (restantes) items.push(`Esperar ${restantes} segundos más con el reporte a la vista.`);
    if (!recorrido) items.push("Bajar hasta el final del reporte.");
    faltantes.replaceChildren(...items.map((t) => Object.assign(document.createElement("li"), { textContent: t })));
    faltantes.hidden = lista;
    boton.disabled = !lista;
    if (lista) boton.removeAttribute("aria-describedby");
    else boton.setAttribute("aria-describedby", "faltantes");
    return lista;
  };

  const avisarSiLista = () => { if (pintar()) decir("Todo listo: ya puedes exportar."); };

  // Cuenta regresiva. El servidor tiene su propio reloj: esto solo la muestra.
  if (restantes > 0) {
    const reloj = setInterval(() => {
      restantes = Math.max(0, restantes - 1);
      if (restantes === 0) {
        clearInterval(reloj);
        decir("Ya pasó el tiempo mínimo de lectura.");
        avisarSiLista();
      } else {
        pintar();
      }
    }, 1000);
  }

  const enviar = async (form) => {
    const r = await fetch(form.action, {
      method: "POST",
      body: new FormData(form),
      headers: { Accept: "application/json" },
      credentials: "same-origin",
    });
    const tipo = r.headers.get("Content-Type") || "";
    if (!tipo.includes("application/json")) throw new Error("respuesta inesperada");
    return r.json();
  };

  // Llegar al final: cuenta solo después de haber visto el inicio del reporte,
  // para que una página que carga ya abajo no lo dé por leído. Si falla, queda el botón.
  const formFinal = document.getElementById("form-final");
  const avisoFinal = document.getElementById("aviso-final");
  const inicio = document.getElementById("t-reporte");
  const fin = document.getElementById("exportar");
  if (!recorrido && inicio && "IntersectionObserver" in window) {
    let vioInicio = false;
    const alFinal = new IntersectionObserver(async (entradas) => {
      if (!vioInicio || !entradas.some((e) => e.isIntersecting)) return;
      alFinal.disconnect();
      try {
        const datos = await enviar(formFinal);
        if (datos.ok) {
          recorrido = true;
          formFinal.hidden = true;
          decir("Llegaste al final del reporte.");
          avisarSiLista();
        } else {
          avisoFinal.textContent = datos.mensaje || "No se pudo registrar. Actualiza la página.";
          avisoFinal.hidden = false;
          decir(avisoFinal.textContent);
        }
      } catch { /* queda el botón "Confirmar que llegué al final" */ }
    });
    const alInicio = new IntersectionObserver((entradas) => {
      if (!entradas.some((e) => e.isIntersecting)) return;
      vioInicio = true;
      alInicio.disconnect();
      alFinal.observe(fin);
    });
    alInicio.observe(inicio);
  }

  // "Revisada" sin recargar el reporte completo.
  document.querySelectorAll("form.marcar").forEach((form) => {
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const b = form.querySelector("button");
      if (b.disabled) return; // doble toque
      b.disabled = true;
      try {
        const datos = await enviar(form);
        const persona = form.closest(".persona-anomalias");
        if (datos.ok) {
          const hecho = Object.assign(document.createElement("p"), {
            className: "estado-marca",
            textContent: "Revisada.",
          });
          persona.classList.add("revisada");
          form.replaceWith(hecho);
          pendientes = Math.max(0, pendientes - 1);
          decir(`${persona.querySelector("h3").textContent}: revisada.`);
          avisarSiLista();
        } else {
          // Con datos viejos no tiene caso reintentar: hay que actualizar la página.
          let aviso = form.previousElementSibling;
          if (!aviso || !aviso.classList.contains("aviso")) {
            aviso = Object.assign(document.createElement("p"), { className: "aviso" });
            form.before(aviso);
          }
          aviso.textContent = datos.mensaje || "No se pudo marcar. Actualiza la página.";
          decir(aviso.textContent);
        }
      } catch {
        form.submit(); // sin respuesta útil: el envío normal se encarga
      }
    });
  });

  pintar();
})();
