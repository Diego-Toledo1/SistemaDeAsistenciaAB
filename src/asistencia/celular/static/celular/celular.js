"use strict";
(() => {
  const ACCIONES = {
    ENTRADA: { boton: "Registrar entrada", hecho: "Entrada registrada", ya: "tu entrada" },
    SALIDA_COMIDA: { boton: "Salir a comer", hecho: "Salida a comer registrada", ya: "tu salida a comer" },
    REGRESO_COMIDA: { boton: "Regresar de comer", hecho: "Regreso de comer registrado", ya: "tu regreso de comer" },
    SALIDA: { boton: "Registrar salida", hecho: "Salida registrada", ya: "tu salida" },
  };
  const ESPERA_RED_MS = 15000;
  const ESPERA_UBICACION_MS = 5000;
  const RECARGAR_TRAS_MS = 6 * 60 * 60 * 1000;
  const ENTRE_RECARGAS_MS = 10 * 60 * 1000;
  const CALMA_MS = 800; // tras cambiar de pantalla, para que un doble toque no la oprima
  const INTENTOS_ANTES_DE_SALIR = 2;
  const AVISAR_CIERRE_S = 60; // al escribir la duda, la cuenta regresiva solo al final
  const DUDA_MAXIMA = 300;
  const AVISAR_CARACTERES = 50;

  const vista = document.getElementById("vista");
  const relojVisible = document.getElementById("reloj");
  // D-080: con una persona a la vista, el título lleva su empresa (D-078); si no, es neutro.
  const titulo = document.getElementById("empresa");
  const NEUTRO = titulo.textContent;
  const csrf = document.querySelector('meta[name="csrf-token"]').content;
  const cargada = Date.now();
  // La hora que se registra es la del servidor; este reloj se ajusta con cada respuesta.
  let desfase = Number(vista.dataset.ahora) - Date.now();
  let escrito = "";
  let turno = 0; // cambia con cada pantalla: una respuesta tardía no pisa la actual
  let temporizador = 0;
  let revisarPlazo = null;
  let audio = null;
  let pendiente = null; // checada enviada sin respuesta: se reintenta igual

  // --- Piezas -----------------------------------------------------------------

  function el(tag, props, ...hijos) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (k === "class") n.className = v;
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else if (k in n && k !== "autocorrect") n[k] = v;
      else n.setAttribute(k, v);
    }
    n.append(...hijos.filter((h) => h !== null && h !== undefined));
    return n;
  }

  let formato = null;
  try {
    formato = new Intl.DateTimeFormat("en-US", {
      timeZone: vista.dataset.zona, hour: "numeric", minute: "2-digit", hour12: true,
    });
  } catch { /* zona que este navegador no conoce: sin reloj, pero se puede checar */ }
  function pintarReloj() {
    if (!formato) return;
    const p = Object.fromEntries(formato.formatToParts(Date.now() + desfase).map((x) => [x.type, x.value]));
    relojVisible.textContent = p.hour + ":" + p.minute + (p.dayPeriod === "AM" ? " a.m." : " p.m.");
  }

  // Un toque solo vale si empezó cuando la pantalla ya llevaba un momento a la
  // vista. Si la persona sigue tocando, la espera vuelve a empezar.
  let calmaHasta = 0;
  let finDeCalma = 0;
  let toqueValido = null; // null: sin dedo desde que se pintó (teclado, lector de pantalla)
  const apoyados = new Set();
  function calmar() {
    calmaHasta = performance.now() + CALMA_MS;
    vista.classList.add("calma"); // el botón se ve atenuado mientras no responde
    clearTimeout(finDeCalma);
    finDeCalma = setTimeout(() => vista.classList.remove("calma"), CALMA_MS);
  }
  document.addEventListener("pointerdown", (e) => {
    apoyados.add(e.pointerId);
    toqueValido = performance.now() >= calmaHasta;
    if (!toqueValido) calmar();
  }, true);
  for (const tipo of ["pointerup", "pointercancel"]) {
    document.addEventListener(tipo, (e) => apoyados.delete(e.pointerId), true);
  }
  function frenar(e) {
    const conDedo = e.type === "click" && e.detail > 0 && toqueValido !== null;
    if (conDedo ? toqueValido : performance.now() >= calmaHasta) return;
    e.preventDefault();
    e.stopPropagation();
  }
  vista.addEventListener("click", frenar, true);
  vista.addEventListener("submit", frenar, true);

  function parar() {
    clearInterval(temporizador);
    revisarPlazo = null;
  }

  function plazo(segundos, alTic) {
    parar();
    const limite = Date.now() + segundos * 1000;
    // Por hora límite y no por tics: con la pantalla apagada los tics se detienen.
    revisarPlazo = () => {
      const faltan = Math.ceil((limite - Date.now()) / 1000);
      // También si el reloj del celular se atrasó: el nombre no se queda a la vista.
      if (faltan <= 0 || faltan > segundos + 1) inicio();
      else if (alTic) alTic(faltan);
    };
    temporizador = setInterval(() => revisarPlazo && revisarPlazo(), 1000);
  }
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) apoyados.clear(); // un dedo cuyo levantamiento no llegó
    if (!document.hidden && revisarPlazo) revisarPlazo();
  });

  function pintar(nodos, corrida, empresa) {
    turno += 1;
    titulo.textContent = empresa ? empresa + " - " + NEUTRO : NEUTRO;
    parar();
    calmar();
    toqueValido = apoyados.size ? false : null; // un dedo que ya estaba puesto no cuenta
    vista.classList.toggle("corrida", Boolean(corrida));
    vista.replaceChildren(...nodos);
    vista.scrollTop = 0;
    const foco = vista.querySelector("[data-foco]");
    if (foco) {
      if (foco.tagName === "H1") {
        // El foco anuncia el título y, con él, el resto del mensaje.
        foco.tabIndex = -1;
        const resto = [...vista.querySelectorAll("p:not(.cuenta), .hora")];
        resto.forEach((n, i) => { n.id = "detalle" + i; });
        if (resto.length) foco.setAttribute("aria-describedby", resto.map((n) => n.id).join(" "));
      }
      foco.focus({ preventScroll: true });
    }
    return turno;
  }

  function regresar(destino, segundos, texto) {
    const p = el("p", { class: "cuenta", "aria-hidden": "true" });
    const escribir = (n) => { p.textContent = texto + " en " + n + (n === 1 ? " segundo" : " segundos"); };
    escribir(segundos);
    destino.append(p);
    plazo(segundos, escribir);
  }

  function avisarCorrecto() {
    if (navigator.vibrate) navigator.vibrate([120, 60, 120]);
    if (!audio || audio.state !== "running") return;
    [660, 880].forEach((f, i) => {
      const o = audio.createOscillator();
      const g = audio.createGain();
      o.frequency.value = f;
      o.connect(g).connect(audio.destination);
      const t = audio.currentTime + i * 0.16;
      g.gain.setValueAtTime(0.25, t);
      g.gain.exponentialRampToValueAtTime(0.001, t + 0.15);
      o.start(t);
      o.stop(t + 0.16);
    });
  }
  function prepararSonido() {
    // Los navegadores solo dejan sonar después de un toque.
    try {
      audio = audio || new AudioContext();
      audio.resume();
    } catch { audio = null; }
  }

  // --- Red --------------------------------------------------------------------

  class SinRespuesta extends Error {}
  class RespuestaIlegible extends SinRespuesta {}

  const esTexto = (x) => typeof x === "string" && x !== "";
  const esTipo = (x) => Object.keys(ACCIONES).includes(x);
  const esCuenta = (x) => Number.isInteger(x) && x >= 0;
  const ES_PERSONA = (d) => esTexto(d.ficha) && esTexto(d.nombre) && esTexto(d.empresa) && (d.puesto === null || esTexto(d.puesto))
    && (d.siguiente === null || esTipo(d.siguiente))
    && (d.duda === null || (Boolean(d.duda) && esTexto(d.duda.ficha) && esCuenta(d.duda.limite) && esCuenta(d.duda.restantes)))
    && (d.reciente === null || (Boolean(d.reciente) && esTipo(d.reciente.tipo) && esTexto(d.reciente.hora)));
  const ES_CHECADA = (d) => esTipo(d.tipo) && /^\d{1,2}:\d\d [ap]\.m\.$/.test(d.hora);
  const ES_DUDA = (d) => d.enviada === true;

  async function enviar(url, datos, valida) {
    const control = new AbortController();
    const limite = setTimeout(() => control.abort(), ESPERA_RED_MS);
    let r;
    try {
      r = await fetch(url, {
        method: "POST", credentials: "same-origin", cache: "no-store", redirect: "error", signal: control.signal,
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
        body: JSON.stringify(datos),
      });
      if (r.status === 403) return { error: "recargar" };
      const texto = await r.text();
      let cuerpo;
      try { cuerpo = JSON.parse(texto); } catch { throw new RespuestaIlegible(); }
      const buena = cuerpo && (r.ok ? valida(cuerpo) : esTexto(cuerpo.error));
      if (!buena) throw new RespuestaIlegible();
      if (typeof cuerpo.ahora === "number") { desfase = cuerpo.ahora - Date.now(); pintarReloj(); }
      return cuerpo;
    } catch (e) {
      // Cortada, lenta o ilegible: no se sabe si el servidor la atendió.
      throw e instanceof SinRespuesta ? e : new SinRespuesta();
    } finally {
      clearTimeout(limite);
    }
  }

  function ubicacion() {
    if (!navigator.geolocation) return Promise.resolve(null);
    return new Promise((listo) => {
      // Con el permiso sin contestar, el navegador no cuenta su propio límite.
      setTimeout(() => listo(null), ESPERA_UBICACION_MS);
      navigator.geolocation.getCurrentPosition(
        (p) => listo({ latitud: p.coords.latitude, longitud: p.coords.longitude, precision: p.coords.accuracy }),
        () => listo(null),
        { enableHighAccuracy: true, maximumAge: 60000, timeout: ESPERA_UBICACION_MS },
      );
    });
  }

  // --- Pantallas ---------------------------------------------------------------

  function inicio() {
    escrito = "";
    pendiente = null;
    pedirNombre();
    if (Date.now() - cargada > RECARGAR_TRAS_MS) recargarSiSePuede();
  }

  // Renueva la página y la cookie. Primero comprueba que el servidor conteste:
  // recargar sin señal dejaría la pantalla de error del navegador.
  let recargando = false;
  let ultimaRecarga = 0;
  async function recargarSiSePuede() {
    if (recargando || Date.now() - ultimaRecarga < ENTRE_RECARGAS_MS) return;
    recargando = true;
    const mio = turno;
    try {
      const r = await fetch(vista.dataset.inicio, { cache: "no-store", credentials: "same-origin" });
      if (r.ok && mio === turno && !escrito) {
        // Sin campo ni botón: la recarga no puede cortar una checada.
        pintar([el("div", { class: "cuerpo" }, el("h1", { "data-foco": "" }, "Actualizando…"))]);
        plazo(30);
        ultimaRecarga = Date.now();
        location.reload();
      }
    } catch { /* sigue con la página actual */ } finally { recargando = false; }
  }

  function pedirNombre(titulo, detalle) {
    const campo = el("input", {
      class: "campo", id: "campo", name: "nombre", type: "text", autocomplete: "off", autocorrect: "off",
      spellcheck: false, autocapitalize: "words", maxLength: 200, value: escrito, "data-foco": "",
      oninput: (e) => { escrito = e.target.value; olvidar(); },
    });
    if (titulo) {
      campo.setAttribute("aria-describedby", "aviso");
      campo.setAttribute("aria-invalid", "true");
    }
    const continuar = el("button", { class: "accion nombre", type: "submit" }, "Continuar");
    const estado = el("p", { class: "oculto", role: "status" });
    pintar([el("form", {
      class: "vista", noValidate: true,
      onsubmit: (e) => { e.preventDefault(); if (!campo.readOnly) identificar(campo, continuar, estado); },
    },
    el("div", { class: "cuerpo" },
      el("h1", {}, el("label", { htmlFor: "campo" }, "Escribe tu nombre completo")), campo,
      titulo ? el("div", { class: "aviso", id: "aviso", role: "alert" }, el("strong", {}, titulo), el("p", {}, detalle)) : null, estado),
    continuar)]);
    olvidar();
  }

  // Un nombre a medio escribir no se queda a la vista del siguiente.
  function olvidar() {
    parar();
    if (escrito) plazo(60);
  }

  async function identificar(campo, continuar, estado) {
    prepararSonido();
    if (!escrito.trim()) {
      pedirNombre("Falta tu nombre", "Escríbelo completo y oprime Continuar.");
      return;
    }
    parar();
    // Sin ``disabled``: perdería el foco y no se anunciaría.
    continuar.setAttribute("aria-disabled", "true");
    campo.readOnly = true;
    continuar.textContent = "Buscando…";
    estado.textContent = "Buscando…";
    const mio = turno;
    let r;
    try {
      r = await enviar(vista.dataset.identificar, { nombre: escrito }, ES_PERSONA);
    } catch (e) {
      r = { error: e instanceof RespuestaIlegible ? "ilegible" : "sin_red" };
    }
    if (mio !== turno) return;
    if (r.error) mostrarError(r);
    else if (r.reciente) yaRegistrada(r);
    else if (!r.siguiente) terminada(r);
    else boton(r);
  }

  function boton(persona, id) {
    const solicitud = {
      persona, nombre: persona.nombre, ficha: persona.ficha, tipo: persona.siguiente,
      id_solicitud: id || crypto.randomUUID(), fallos: 0,
    };
    const cuerpo = el("div", { class: "cuerpo" }, el("h1", { "data-foco": "" }, persona.nombre));
    if (persona.puesto) cuerpo.append(el("p", { class: "puesto" }, persona.puesto));
    cuerpo.append(el("div", { class: "fila" },
      el("button", { class: "secundario", type: "button", onclick: inicio }, "No soy yo"),
      persona.duda ? botonDuda(persona) : null));
    pintar([cuerpo, el("button", {
      class: "accion " + persona.siguiente, type: "button", onclick: () => checar(solicitud),
    }, ACCIONES[persona.siguiente].boton)], true, persona.empresa);
    regresar(cuerpo, 30, "Se cierra");
  }

  async function checar(solicitud) {
    prepararSonido();
    if (!navigator.onLine && !solicitud.fallos) {
      // Nada se envió. Se vuelve al botón, con el nombre y "No soy yo" a la
      // vista, para que otra persona no registre a esta.
      sinRed([solicitud.nombre], () => boton(solicitud.persona, solicitud.id_solicitud), solicitud.persona.empresa);
      return;
    }
    const mio = pintar([
      el("div", { class: "cuerpo" }, el("h1", { "data-foco": "" }, solicitud.nombre), el("p", { class: "oculto" }, "Registrando…")),
      el("button", { class: "accion " + solicitud.tipo, type: "button", disabled: true }, "Registrando…"),
    ], true, solicitud.persona.empresa);
    if (solicitud.ubicacion === undefined) solicitud.ubicacion = await ubicacion();
    if (mio !== turno) return;
    pendiente = solicitud;
    let r;
    try {
      r = await enviar(vista.dataset.checar, {
        ficha: solicitud.ficha, tipo: solicitud.tipo, id_solicitud: solicitud.id_solicitud, ubicacion: solicitud.ubicacion,
      }, ES_CHECADA);
    } catch {
      solicitud.fallos += 1;
      if (mio === turno) sinRespuesta(solicitud);
      return;
    }
    if (mio !== turno) return;
    pendiente = null;
    if (r.error) mostrarError(r, solicitud);
    else confirmar(r, solicitud.persona);
  }

  function confirmar(r, persona) {
    const [reloj, franja] = r.hora.split(" ");
    const caja = el("div", { class: "hecho " + r.tipo },
      el("h1", { "data-foco": "" }, ACCIONES[r.tipo].hecho),
      el("div", { class: "hora" }, reloj + " ", el("small", {}, franja)),
      el("p", {}, persona.nombre));
    pintar([caja], false, persona.empresa);
    regresar(caja, 5, "Regresa al inicio");
    try { avisarCorrecto(); } catch { /* sin sonido */ }
  }

  function mensaje(titulo, lineas, etiqueta, accion, opciones) {
    const o = { aviso: false, regresa: true, salida: null, empresa: null, duda: null, ...opciones };
    const cuerpo = el("div", { class: "cuerpo" + (o.aviso ? " alerta" : "") },
      el("h1", { "data-foco": "" }, titulo), ...lineas.map((l) => el("p", {}, l)),
      o.salida ? el("button", { class: "secundario", type: "button", onclick: o.salida }, "Salir sin confirmar") : null,
      o.duda ? botonDuda(o.duda) : null);
    pintar([cuerpo, el("button", { class: "accion nombre", type: "button", onclick: accion }, etiqueta)], true, o.empresa);
    if (o.regresa) regresar(cuerpo, 30, "Se cierra");
  }

  const AVISO = { aviso: true };
  const FIJO = { aviso: true, regresa: false };

  function yaRegistrada(r) {
    mensaje("Ya registraste " + ACCIONES[r.reciente.tipo].ya + " a las " + r.reciente.hora,
      [r.nombre, "No necesitas hacer nada más por ahora."], "Entendido", inicio,
      { empresa: r.empresa, duda: r.duda ? r : null });
  }
  function terminada(r) {
    mensaje("Tu jornada de hoy ya terminó", [r.nombre, "Si crees que hay un error, avisa al administrador."], "Entendido", inicio, { empresa: r.empresa });
  }
  function sinRed(lineas, reintentar, empresa) {
    mensaje("Sin conexión: no se registró", [...lineas, "Acércate a donde haya señal y oprime el botón."], "Intentar otra vez", reintentar, { ...AVISO, empresa });
  }
  function sinRespuesta(solicitud) {
    // El celular es de todos: no se queda bloqueado para siempre por una persona.
    const salida = solicitud.fallos > INTENTOS_ANTES_DE_SALIR ? () => sinConfirmar(solicitud) : null;
    mensaje("No pudimos confirmar tu registro",
      [solicitud.nombre, "Se cortó la señal. Oprime el botón para comprobarlo; no se registrará dos veces."],
      "Comprobar", () => checar(solicitud), { ...FIJO, salida, empresa: solicitud.persona.empresa });
  }
  function sinConfirmar(solicitud) {
    pendiente = null;
    mensaje("Tu registro quedó sin confirmar", [solicitud.nombre, "Puede que sí se haya registrado. Avisa al administrador."],
      "Entendido", inicio, { ...AVISO, empresa: solicitud.persona.empresa });
  }

  // --- Duda (D-063, D-073, D-101) -------------------------------------------
  // Solo entre la entrada y la salida; el servidor lo vuelve a comprobar. No
  // cambia ningún registro: la empresa llama a la persona.

  function botonDuda(persona) {
    return el("button", { class: "secundario", type: "button", onclick: () => abrirDuda(persona) }, "Tengo una duda");
  }

  function abrirDuda(persona) {
    if (!persona.duda.restantes) { limiteDudas(persona, persona.duda.limite); return; }
    const segundos = Number(vista.dataset.dudaSegundos);
    pedirDuda({ persona, texto: "", id_solicitud: crypto.randomUUID(), fallos: 0, cierre: Date.now() + segundos * 1000 });
  }

  function pedirDuda(solicitud, error) {
    const { persona } = solicitud;
    const caracteres = el("p", { class: "cuenta", id: "caracteres" });
    const contar = () => {
      const quedan = DUDA_MAXIMA - solicitud.texto.length;
      caracteres.textContent = quedan > AVISAR_CARACTERES ? "" : "Te quedan " + quedan + (quedan === 1 ? " letra" : " letras");
    };
    const campo = el("textarea", {
      class: "campo duda", id: "campo-duda", name: "duda", maxLength: DUDA_MAXIMA, rows: 4, value: solicitud.texto,
      autocomplete: "off", spellcheck: true, autocapitalize: "sentences", "data-foco": "",
      oninput: (e) => { solicitud.texto = e.target.value; contar(); },
    });
    contar();
    if (error) {
      campo.setAttribute("aria-describedby", "aviso");
      campo.setAttribute("aria-invalid", "true");
    }
    const cuenta = el("p", { class: "cuenta", "aria-hidden": "true" });
    // El lector de pantalla oye una vez que queda un minuto (la cuenta visible no se lee).
    const ultimoMinuto = el("p", { class: "oculto", role: "status" });
    const cuerpo = el("div", { class: "cuerpo" },
      el("p", {}, persona.nombre),
      el("h1", {}, el("label", { htmlFor: "campo-duda" }, "Escribe tu duda")), campo, caracteres,
      error ? el("div", { class: "aviso", id: "aviso", role: "alert" }, el("strong", {}, error)) : null,
      el("button", { class: "secundario", type: "button", onclick: inicio }, "No enviar"), cuenta, ultimoMinuto);
    const enviar = el("button", { class: "accion nombre", type: "submit" }, "Enviar duda");
    pintar([el("form", {
      class: "vista", noValidate: true,
      onsubmit: (e) => { e.preventDefault(); enviarDuda(solicitud); },
    }, cuerpo, enviar)], false, persona.empresa);
    // El plazo cuenta desde que se abrió: corregir el texto no lo alarga (la ficha vence).
    const faltan = Math.ceil((solicitud.cierre - Date.now()) / 1000);
    if (faltan < 1) { inicio(); return; }
    plazo(faltan, (n) => {
      cuenta.textContent = n > AVISAR_CIERRE_S ? "" : "Se cierra en " + n + (n === 1 ? " segundo" : " segundos");
      if (n <= AVISAR_CIERRE_S && !solicitud.avisado) {
        solicitud.avisado = true;
        ultimoMinuto.textContent = "Queda un minuto para enviar tu duda.";
      }
    });
  }

  // Un aviso dentro de la duda dura lo que le queda a la duda, no 30 segundos:
  // así no se pierde lo escrito, y el celular no se queda en esa pantalla.
  function hastaElCierre(solicitud) {
    // Al menos 30 segundos, para que se alcance a leer aunque el plazo esté por vencer.
    plazo(Math.max(30, Math.ceil((solicitud.cierre - Date.now()) / 1000)));
  }

  async function enviarDuda(solicitud) {
    const { persona } = solicitud;
    if (!/\p{L}{3,}/u.test(solicitud.texto)) {
      pedirDuda(solicitud, solicitud.texto.trim() ? "Escribe tu duda con palabras y oprime Enviar duda." : "Escribe tu duda y oprime Enviar duda.");
      return;
    }
    if (!navigator.onLine && !solicitud.fallos) {
      mensaje("Sin conexión: no se envió", [persona.nombre, "Acércate a donde haya señal y oprime el botón. Tu duda sigue escrita."],
        "Intentar otra vez", () => pedirDuda(solicitud), { ...FIJO, empresa: persona.empresa });
      hastaElCierre(solicitud);
      return;
    }
    const mio = pintar([
      el("div", { class: "cuerpo" }, el("h1", { "data-foco": "" }, persona.nombre), el("p", { class: "oculto" }, "Enviando…")),
      el("button", { class: "accion nombre", type: "button", disabled: true }, "Enviando…"),
    ], true, persona.empresa);
    let r;
    try {
      r = await enviar(vista.dataset.duda, {
        ficha: persona.duda.ficha, texto: solicitud.texto, id_solicitud: solicitud.id_solicitud,
      }, ES_DUDA);
    } catch {
      solicitud.fallos += 1;
      if (mio === turno) dudaSinRespuesta(solicitud);
      return;
    }
    if (mio !== turno) return;
    if (!r.error) {
      mensaje("Tu duda se envió", [persona.nombre, "Te llamarán del número de la empresa.", "Tu registro no cambió."],
        "Entendido", inicio, { empresa: persona.empresa });
      try { avisarCorrecto(); } catch { /* sin sonido */ }
      return;
    }
    const conEmpresa = { ...AVISO, empresa: persona.empresa };
    switch (r.error) {
      case "limite_dudas":
        limiteDudas(persona, esCuenta(r.limite) ? r.limite : persona.duda.limite);
        break;
      case "duda_no_permitida":
        mensaje("Ya no se puede enviar una duda", [persona.nombre, "Solo se envía entre tu entrada y tu salida del día.", "Tu duda no se envió."],
          "Entendido", inicio, conEmpresa);
        break;
      case "duda_invalida":
        pedirDuda(solicitud, "Escribe tu duda con palabras y oprime Enviar duda.");
        break;
      case "ficha_invalida":
        mensaje("Escribe tu nombre otra vez", ["Pasó mucho tiempo. Tu duda no se envió."], "Volver", inicio, AVISO);
        break;
      case "no_autorizado":
      case "suspendido":
      case "recargar":
      case "empleado_no_activo":
        mostrarError(r);
        break;
      default:
        // Un envío nuevo: el anterior quedó rechazado y repetirlo daría lo mismo.
        mensaje("No se pudo enviar tu duda", ["Es una falla del sistema, no tuya.", "Tu duda sigue escrita. Si sigue fallando, avisa al administrador."],
          "Intentar otra vez", () => pedirDuda({ ...solicitud, id_solicitud: crypto.randomUUID(), fallos: 0 }), { ...FIJO, empresa: persona.empresa });
        hastaElCierre(solicitud);
    }
  }

  function dudaSinRespuesta(solicitud) {
    const { persona } = solicitud;
    // Como al checar: el celular es de todos y no se queda trabado.
    const salida = solicitud.fallos > INTENTOS_ANTES_DE_SALIR ? () => {
      mensaje("Tu duda quedó sin confirmar", [persona.nombre, "Puede que sí se haya enviado. Si no te llaman, avisa al administrador."],
        "Entendido", inicio, { ...AVISO, empresa: persona.empresa });
    } : null;
    mensaje("No pudimos confirmar el envío",
      [persona.nombre, "Se cortó la señal. Oprime el botón para comprobarlo; no se enviará dos veces.", "Tu registro no cambió."],
      "Comprobar", () => enviarDuda(solicitud), { ...FIJO, salida, empresa: persona.empresa });
    hastaElCierre(solicitud);
  }

  function limiteDudas(persona, limite) {
    mensaje("Ya enviaste " + limite + (limite === 1 ? " duda" : " dudas") + " hoy", [persona.nombre, "Espera la llamada de la empresa."],
      "Entendido", inicio, { empresa: persona.empresa });
  }

  function mostrarError(r, solicitud) {
    // Un envío anterior pudo haberse registrado: no se afirma lo contrario.
    const duda = solicitud && solicitud.fallos ? ["Tu registro anterior quedó sin confirmar."] : [];
    const recargar = () => location.assign(vista.dataset.inicio);
    switch (r.error) {
      case "nombre_no_encontrado":
        pedirNombre("No encontramos ese nombre", "Revísalo y corrige lo que falte. No se registró nada.");
        break;
      case "sin_red":
        sinRed([], () => pedirNombre());
        break;
      case "homonimo":
        mensaje("Pide ayuda al administrador", ["Hay más de una persona con tu nombre.", "No se registró nada."], "Volver", inicio, AVISO);
        break;
      case "demasiados_intentos":
        mensaje("Espera hasta " + r.minutos + (r.minutos === 1 ? " minuto" : " minutos"),
          ["Se escribieron muchos nombres que no existen.", "No se registró nada."], "Volver", inicio, AVISO);
        break;
      case "ficha_invalida":
        mensaje("Escribe tu nombre otra vez", ["Pasó mucho tiempo sin oprimir el botón.", "No se registró nada."], "Volver", inicio, AVISO);
        break;
      case "pantalla_desactualizada":
      case "demasiado_pronto":
        mensaje("Revisa tu registro", ["Tu registro cambió hace un momento.", "Escribe tu nombre para ver qué sigue."], "Volver", inicio, AVISO);
        break;
      case "empleado_no_activo":
        mensaje("Pide ayuda al administrador", ["Tu nombre no está activo.", "No se registró nada."], "Volver", inicio, AVISO);
        break;
      case "jornada_inconsistente":
        mensaje("Pide ayuda al administrador", ["Tus registros de hoy necesitan revisión.", "No se registró nada."], "Volver", inicio, AVISO);
        break;
      case "no_autorizado":
        mensaje("Este celular no está activado", [...duda, "Avisa al administrador. No se puede registrar aquí."], "Revisar otra vez", recargar, FIJO);
        break;
      case "suspendido":
        // La página del inicio muestra el aviso de suspendido (D-127); si un envío
        // anterior quedó sin confirmar, primero se dice.
        if (duda.length) mensaje("Este celular está suspendido", [...duda, "Pide ayuda a tu supervisor."], "Entendido", recargar, FIJO);
        else location.assign(vista.dataset.inicio);
        break;
      case "recargar":
        mensaje("Escribe tu nombre otra vez", [...duda, "La página se actualizó.", "Escribe tu nombre para ver qué sigue."], "Volver", recargar, FIJO);
        break;
      default:
        mensaje("No se pudo registrar", ["Es una falla del sistema, no tuya.", "Intenta otra vez. Si sigue, avisa al administrador."], "Intentar otra vez", inicio, AVISO);
    }
  }

  // Al volver la señal, se comprueba sola la checada que quedó en duda.
  window.addEventListener("online", () => {
    if (pendiente && vista.querySelector(".alerta")) checar(pendiente);
  });
  window.addEventListener("pageshow", (e) => { if (e.persisted) location.reload(); });

  if (navigator.serviceWorker) {
    // Solo para instalar y para la página "Sin conexión"; si falla, todo lo demás sigue.
    navigator.serviceWorker.register(vista.dataset.trabajador, { scope: vista.dataset.inicio }).catch(() => {});
  }
  setInterval(pintarReloj, 1000);
  pintarReloj();
  inicio();
})();
