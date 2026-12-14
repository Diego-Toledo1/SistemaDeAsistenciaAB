// Flujo del empleado en un navegador real. Lo corre correr.sh.
const { chromium } = require("playwright");

const BASE = "http://localhost:8001/celular/";
let bien = 0;
let ultima = () => "";
const mal = [];
let previa = "";
const ok = (nombre, condicion) => { previa = nombre; if (condicion) bien += 1; else mal.push(nombre); };

const NEUTRO = "Servicios de Seguridad Privada y Limpieza";
const PERSONA = { nombre: "Persona Ficticia", ficha: "f", empresa: "Empresa ficticia", puesto: null, siguiente: "ENTRADA", reciente: null, duda: null };
// Respuesta simulada que se queda en espera hasta que la prueba la suelta.
const retener = () => { let soltar; const listo = new Promise((f) => { soltar = f; }); return { listo, soltar }; };
// Tras cambiar de pantalla, el celular ignora los toques un momento (CALMA_MS en
// celular.js) y lo marca con la clase "calma": se espera a que termine, sin enviar nada pendiente.
const calma = (pg) => pg.waitForFunction(() => {
  const v = document.getElementById("vista");
  return v && !v.classList.contains("calma") && !v.querySelector("[aria-disabled='true'], button:disabled");
});
// Con el reloj simulado detenido: avanzarlo hasta que la calma termine.
const pasarCalma = async (pg) => {
  for (let i = 0; i < 100 && (await pg.locator("#vista.calma").count()); i += 1) await pg.clock.runFor(50);
  if (await pg.locator("#vista.calma").count()) throw new Error("La calma no terminó en 5 s de reloj simulado");
};
// La alerta tiene el estilo del sitio: su fondo es el color de aviso de la hoja de estilos
// (sin la hoja, la variable no existe y el fondo queda transparente).
const CON_ESTILO = () => {
  const a = document.querySelector(".alerta");
  if (!a) return false;
  const sonda = document.createElement("i");
  sonda.style.backgroundColor = "var(--aviso)";
  document.body.append(sonda);
  const esperado = getComputedStyle(sonda).backgroundColor;
  sonda.remove();
  const fondo = getComputedStyle(a).backgroundColor;
  return fondo !== "rgba(0, 0, 0, 0)" && fondo === esperado;
};
const PERMISO = { ficha: "d", limite: 3, restantes: 3 };
const EN_JORNADA = { ...PERSONA, siguiente: "SALIDA_COMIDA", duda: PERMISO };

// Botón "Tengo una duda" (D-063, D-073, D-101), con respuestas simuladas.
async function dudas({ p, ok, identificar, pulsar, texto, titulo }) {
  const abrir = async (persona = EN_JORNADA, campo = true) => {
    await p.route("**/identificar/", (r) => r.fulfill({ json: persona }));
    await identificar("x");
    await pulsar('button:text-is("Tengo una duda")');
    if (campo) await p.waitForSelector("#campo-duda");
  };
  // Sin permiso (sin entrada o ya salió): no hay botón.
  for (const persona of [{ ...PERSONA, duda: null }, { ...PERSONA, siguiente: null, duda: null }]) {
    await p.route("**/identificar/", (r) => r.fulfill({ json: persona }));
    await identificar("x");
    ok("sin permiso no hay botón " + persona.siguiente, (await p.locator('button:text-is("Tengo una duda")').count()) === 0);
    await p.unrouteAll();
  }
  // Jornada terminada: tampoco (D-101).
  await p.route("**/identificar/", (r) => r.fulfill({ json: { ...PERSONA, siguiente: null, duda: null } }));
  await identificar("x");
  ok("terminada sin botón", (await texto()).includes("Tu jornada de hoy ya terminó") && !(await texto()).includes("Tengo una duda"));
  await p.unrouteAll();
  // "Ya registraste" con permiso: sí.
  await p.route("**/identificar/", (r) => r.fulfill({ json: { ...PERSONA, siguiente: null, reciente: { tipo: "ENTRADA", hora: "7:02 a.m." }, duda: PERMISO } }));
  await identificar("x");
  ok("ya registraste con botón", (await p.locator('button:text-is("Tengo una duda")').count()) === 1);
  await p.unrouteAll();

  // Envío correcto, con doble toque: una sola petición.
  let cuerpos = [];
  // La respuesta se retiene hasta después del doble toque: el segundo toque llega con el envío en curso.
  const lenta = retener();
  await p.route("**/duda/", async (r) => { cuerpos.push(r.request().postDataJSON()); await lenta.listo; await r.fulfill({ json: { enviada: true } }); });
  await abrir();
  ok("la duda tiene su empresa", (await titulo()) === "Empresa ficticia - " + NEUTRO);
  ok("el campo recibe el foco", await p.evaluate(() => document.activeElement.id === "campo-duda"));
  ok("se ve la persona", (await texto()).includes("Persona Ficticia"));
  await pulsar('button:text-is("Enviar duda")');
  ok("vacía no se envía", (await texto()).includes("Escribe tu duda y oprime Enviar duda.") && cuerpos.length === 0);
  ok("aviso ligado al campo", (await p.getAttribute("#campo-duda", "aria-describedby")) === "aviso");
  await p.fill("#campo-duda", "123 456");
  await pulsar('button:text-is("Enviar duda")');
  ok("números solos no se envían", (await texto()).includes("con palabras") && cuerpos.length === 0);
  ok("conserva lo escrito", (await p.inputValue("#campo-duda")) === "123 456");
  await p.fill("#campo-duda", "No llegó mi relevo");
  await calma(p);
  await p.locator('button:text-is("Enviar duda")').dblclick();
  lenta.soltar();
  await p.waitForSelector("text=Tu duda se envió");
  ok("doble toque: un envío", cuerpos.length === 1);
  ok("envía ficha de duda y texto", cuerpos[0].ficha === "d" && cuerpos[0].texto === "No llegó mi relevo" && /^[0-9a-f-]{36}$/.test(cuerpos[0].id_solicitud));
  ok("confirmación dice que llamarán", (await texto()).includes("Te llamarán del número de la empresa") && (await texto()).includes("Tu registro no cambió"));
  await pulsar('button:text-is("Entendido")');
  await p.waitForSelector("#campo");
  ok("al terminar, título neutro", (await titulo()) === NEUTRO);
  await p.unrouteAll();

  // "No enviar" regresa al inicio sin enviar.
  cuerpos = [];
  await p.route("**/duda/", (r) => { cuerpos.push(1); r.fulfill({ json: { enviada: true } }); });
  await abrir();
  await p.fill("#campo-duda", "Me equivoqué");
  await pulsar('button:text-is("No enviar")');
  await p.waitForSelector("#campo");
  ok("no enviar no envía", cuerpos.length === 0 && (await p.inputValue("#campo")) === "");
  await p.unrouteAll();

  // Ya no le quedan: avisa sin pedir el texto.
  await abrir({ ...EN_JORNADA, duda: { ...PERMISO, restantes: 0 } }, false);
  ok("sin restantes avisa", (await texto()).includes("Ya enviaste 3 dudas hoy") && (await texto()).includes("Espera la llamada"));
  ok("sin restantes no pide texto", (await p.locator("#campo-duda").count()) === 0);
  await p.unrouteAll();

  // Respuestas de error del servidor.
  let primera = "";
  for (const [cuerpo, frase] of [
    [{ error: "limite_dudas", limite: 1 }, "Ya enviaste 1 duda hoy"],
    [{ error: "duda_no_permitida" }, "Ya no se puede enviar una duda"],
    [{ error: "duda_invalida" }, "con palabras"],
    [{ error: "ficha_invalida" }, "Tu duda no se envió"],
    [{ error: "empleado_no_activo" }, "no está activo"],
    [{ error: "fallo" }, "No se pudo enviar tu duda"],
    [{ error: "solicitud_invalida" }, "No se pudo enviar tu duda"],
  ]) {
    await p.route("**/duda/", (r) => { primera = r.request().postDataJSON().id_solicitud; r.fulfill({ status: 422, json: cuerpo }); });
    await abrir();
    await p.fill("#campo-duda", "Una duda de prueba");
    await pulsar('button:text-is("Enviar duda")');
    await p.waitForFunction(() => !document.querySelector(".accion[disabled]"));
    ok("error " + cuerpo.error, (await texto()).includes(frase));
    if (cuerpo.error === "fallo") {
      ok("falla no se cierra a los 30 segundos", !(await texto()).includes("Se cierra"));
      const antes = [];
      await p.unrouteAll();
      await p.route("**/duda/", (q) => { antes.push(q.request().postDataJSON()); q.fulfill({ json: { enviada: true } }); });
      await pulsar('button:text-is("Intentar otra vez")');
      ok("falla: vuelve con el texto", (await p.inputValue("#campo-duda")) === "Una duda de prueba");
      await pulsar('button:text-is("Enviar duda")');
      await p.waitForSelector("text=Tu duda se envió");
      ok("falla: reintenta con otra solicitud", antes.length === 1 && antes[0].id_solicitud !== primera);
    }
    if (cuerpo.error === "duda_invalida") ok("inválida conserva el texto", (await p.inputValue("#campo-duda")) === "Una duda de prueba");
    await p.unrouteAll();
  }

  // Se corta la señal: se comprueba con la misma solicitud, sin duplicar.
  const ids = [];
  let veces = 0;
  await p.route("**/duda/", async (r) => {
    ids.push(r.request().postDataJSON().id_solicitud);
    if (veces++ === 0) await r.abort("connectionreset"); else await r.fulfill({ json: { enviada: true } });
  });
  await abrir();
  await p.fill("#campo-duda", "Duda con mala señal");
  await pulsar('button:text-is("Enviar duda")');
  await p.waitForSelector("text=No pudimos confirmar el envío");
  ok("sin respuesta conserva la empresa", (await titulo()) === "Empresa ficticia - " + NEUTRO);
  await pulsar('button:text-is("Comprobar")');
  await p.waitForSelector("text=Tu duda se envió");
  ok("comprobada con la misma solicitud", ids.length === 2 && ids[0] === ids[1]);
  await p.unrouteAll();
  // Sin conexión antes de enviar: no envía y el texto sigue escrito.
  cuerpos = [];
  await p.route("**/duda/", (r) => { cuerpos.push(1); r.fulfill({ json: { enviada: true } }); });
  await abrir();
  await p.fill("#campo-duda", "Duda sin señal");
  await p.context().setOffline(true);
  await pulsar('button:text-is("Enviar duda")');
  await p.waitForSelector("text=Sin conexión: no se envió");
  ok("sin red no envía la duda", cuerpos.length === 0);
  ok("sin red no se cierra a los 30 segundos", !(await texto()).includes("Se cierra"));
  await p.context().setOffline(false);
  await pulsar('button:text-is("Intentar otra vez")');
  ok("al reintentar, el texto sigue", (await p.inputValue("#campo-duda")) === "Duda sin señal");
  await p.unrouteAll();
  // Respuesta que no es la esperada: no se afirma que se envió.
  await p.route("**/duda/", (r) => r.fulfill({ json: { enviada: "sí" } }));
  await abrir();
  await p.fill("#campo-duda", "Duda rara");
  await pulsar('button:text-is("Enviar duda")');
  await p.waitForSelector("text=No pudimos confirmar el envío");
  ok("respuesta ilegible no afirma", !(await texto()).includes("Tu duda se envió"));
  await p.unrouteAll();
  // Permiso mal formado: no se confía en la respuesta.
  for (const duda of [{ ficha: "", limite: 3, restantes: 3 }, { ficha: "d", limite: -1, restantes: 3 }, { ficha: "d", limite: 3, restantes: 1.5 }, "d"]) {
    await p.route("**/identificar/", (r) => r.fulfill({ json: { ...EN_JORNADA, duda } }));
    await identificar("x");
    ok("permiso inválido " + JSON.stringify(duda), (await texto()).includes("No se pudo registrar"));
    await p.unrouteAll();
  }

  // El plazo: la cuenta regresiva sale al final y al vencer regresa al inicio.
  await p.route("**/identificar/", (r) => r.fulfill({ json: EN_JORNADA }));
  await identificar("x");
  await p.evaluate(() => { document.getElementById("vista").dataset.dudaSegundos = "4"; });
  await pulsar('button:text-is("Tengo una duda")');
  await p.fill("#campo-duda", "Algo a medias");
  await p.waitForFunction(() => /Se cierra en \d segundo/.test((document.querySelector(".cuenta:not(#caracteres)") || {}).textContent));
  ok("cuenta regresiva al final", true);
  ok("el lector oye el último minuto", (await p.locator('.oculto[role="status"]').last().textContent()) === "Queda un minuto para enviar tu duda.");
  await p.waitForSelector("#campo", { timeout: 8000 });
  ok("al vencer, regresa al inicio sin el texto", (await p.inputValue("#campo")) === "" && (await titulo()) === NEUTRO);
  await p.unrouteAll();
  await abrir();
  ok("con 10 minutos no hay cuenta a la vista", (await p.locator(".cuenta:not(#caracteres)").textContent()) === "");
  await p.fill("#campo-duda", "duda ".repeat(20));
  ok("sin contador lejos del límite", (await p.locator("#caracteres").textContent()) === "");
  await p.fill("#campo-duda", "x".repeat(260));
  ok("contador cerca del límite", (await p.locator("#caracteres").textContent()) === "Te quedan 40 letras");
  await p.fill("#campo-duda", "x".repeat(400));
  ok("no pasa de 300", (await p.inputValue("#campo-duda")).length === 300 && (await p.locator("#caracteres").textContent()) === "Te quedan 0 letras");
  await p.unrouteAll();

  // Tamaños: el campo, "No enviar" y "Enviar duda" a la vista (también con el teclado abierto).
  for (const [w, h] of [[320, 568], [360, 330], [412, 400], [206, 410], [640, 360]]) {
    await p.setViewportSize({ width: w, height: h });
    await abrir();
    const m = await p.evaluate(() => {
      const c = document.querySelector(".celular").getBoundingClientRect();
      const a = document.querySelector(".accion").getBoundingClientRect();
      const t = document.querySelector("#campo-duda").getBoundingClientRect();
      return { ancho: document.documentElement.scrollWidth <= innerWidth, boton: a.top < c.bottom - 20 && a.height >= 44, campo: t.height >= 40 && t.top < a.top };
    });
    ok(`duda ${w}x${h} ancho`, m.ancho);
    ok(`duda ${w}x${h} botón`, m.boton);
    ok(`duda ${w}x${h} campo`, m.campo);
    await p.screenshot({ path: `${process.env.CAPTURAS}/duda-${w}x${h}.png` });
    await p.unrouteAll();
  }
  await p.setViewportSize({ width: 412, height: 820 });
}

async function extras({ p, ok, identificar, pulsar, texto, ctx, contextoAparte }) {
  // Toques y tiempos con reloj simulado detenido y respuestas retenidas: el orden de
  // los toques lo fija la prueba, no la velocidad de la máquina. En un contexto aparte:
  // el reloj simulado vale para todo el contexto y detendría también las otras páginas.
  const rc = await contextoAparte();
  const r = await rc.newPage();
  await r.clock.install();
  await r.goto(BASE);
  await r.clock.pauseAt(Date.now() + 1000);
  const enPantalla = async () => (await r.locator("#vista").innerText()).replace(/\s+/g, " ");
  const darNombre = async () => {
    await r.goto(BASE);
    await r.fill("#campo", "x");
    await pasarCalma(r);
  };
  // Cierre de cada caso: un toque válido registra exactamente una vez. Si un toque
  // anterior hubiera enviado algo, el conteo daría más de uno.
  const registrarUnaVez = async (nombre, envios) => {
    await pasarCalma(r);
    await r.mouse.click(206, 780);
    await r.waitForSelector(".hecho");
    ok(nombre, envios() === 1);
  };
  const toqueEnCalma = async (nombre) => {
    ok(nombre + ": el toque cae en la calma", (await r.locator("#vista.calma").count()) === 1);
    await r.mouse.click(206, 780);
  };
  // Doble toque en "Continuar": el segundo cae con la búsqueda en curso o sobre el botón
  // nuevo durante la calma. Nunca registra sin ver el nombre.
  for (const hueco of [null, 0, 150, 400]) {
    let envios = 0;
    const respuesta = retener();
    await r.route("**/identificar/", async (x) => { await respuesta.listo; await x.fulfill({ json: PERSONA }); });
    await r.route("**/checar/", async (x) => { envios += 1; await x.fulfill({ json: { tipo: "ENTRADA", hora: "7:02 a.m." } }); });
    await darNombre();
    await r.mouse.click(206, 780);
    if (hueco === null) await r.mouse.click(206, 780);
    respuesta.soltar();
    await r.waitForSelector(".secundario");
    if (hueco !== null) {
      await r.clock.runFor(hueco);
      await toqueEnCalma(`doble toque ${hueco}`);
    }
    ok(`doble toque ${hueco}`, (await enPantalla()).includes("No soy yo"));
    await registrarUnaVez(`doble toque ${hueco}: un solo registro`, () => envios);
    await r.unrouteAll();
  }
  {
    // Toques seguidos mientras busca y después de que aparece el botón: cada toque
    // dentro de la calma la vuelve a empezar.
    let envios = 0;
    const respuesta = retener();
    await r.route("**/identificar/", async (x) => { await respuesta.listo; await x.fulfill({ json: PERSONA }); });
    await r.route("**/checar/", async (x) => { envios += 1; await x.fulfill({ json: { tipo: "ENTRADA", hora: "7:02 a.m." } }); });
    await darNombre();
    for (let i = 0; i < 14; i += 1) {
      await r.mouse.click(206, 780);
      if (i === 5) { respuesta.soltar(); await r.waitForSelector(".secundario"); }
      await r.clock.runFor(250);
    }
    ok("toques seguidos no registran", (await enPantalla()).includes("No soy yo"));
    await registrarUnaVez("toques seguidos: un solo registro", () => envios);
    await r.unrouteAll();
  }
  // Pulsación que empieza antes de cambiar la pantalla y termina después.
  {
    let envios = 0;
    const respuesta = retener();
    await r.route("**/identificar/", async (x) => { await respuesta.listo; await x.fulfill({ json: PERSONA }); });
    await r.route("**/checar/", async (x) => { envios += 1; await x.fulfill({ json: { tipo: "ENTRADA", hora: "7:02 a.m." } }); });
    await darNombre();
    await r.keyboard.press("Enter");
    await r.mouse.move(206, 780);
    await r.mouse.down();
    respuesta.soltar();
    await r.waitForSelector(".secundario");
    // El dedo sigue puesto hasta después de la calma.
    await pasarCalma(r);
    await r.mouse.up();
    await r.locator(".accion").evaluate((b) => b.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail: 1 })));
    ok("pulsación que cruza el cambio", envios === 0 && (await enPantalla()).includes("No soy yo"));
    // Clic de un servicio de accesibilidad: sin dedo, pasada la calma.
    await r.unroute("**/identificar/");
    await r.route("**/identificar/", (x) => x.fulfill({ json: PERSONA }));
    await darNombre();
    await r.click('button:text-is("Continuar")');
    await r.waitForSelector(".secundario");
    await pasarCalma(r);
    ok("botón ya sin atenuar", !(await r.locator("#vista.calma").count()));
    await r.locator(".accion").evaluate((b) => b.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail: 1 })));
    await r.waitForSelector(".hecho");
    ok("clic sin dedo funciona", envios === 1);
    await r.unrouteAll();
  }
  // Enter sostenido tampoco.
  {
    let envios = 0;
    await r.route("**/identificar/", (x) => x.fulfill({ json: PERSONA }));
    await r.route("**/checar/", async (x) => { envios += 1; await x.fulfill({ json: { tipo: "ENTRADA", hora: "7:02 a.m." } }); });
    await darNombre();
    await r.keyboard.press("Enter");
    await r.waitForSelector(".secundario");
    await r.locator(".accion").focus();
    await r.keyboard.press("Enter");
    ok("Enter repetido: sigue el botón", (await enPantalla()).includes("No soy yo"));
    await registrarUnaVez("Enter repetido no registra", () => envios);
    await r.unrouteAll();
  }
  await rc.close();
  // Respuestas con forma inesperada.
  for (const [cuerpo, estado] of [["{}", 200], ["<h1>x</h1>", 500], ["null", 200], ['{"error":5}', 500]]) {
    await p.route("**/identificar/", (r) => r.fulfill({ status: estado, body: cuerpo, contentType: "application/json" }));
    await identificar("x");
    ok("identificar ilegible " + cuerpo, (await texto()).includes("falla del sistema"));
    await p.unrouteAll();
    await p.route("**/identificar/", (r) => r.fulfill({ json: PERSONA }));
    await p.route("**/checar/", (r) => r.fulfill({ status: estado, body: cuerpo, contentType: "application/json" }));
    await identificar("x");
    await pulsar(".accion");
    await p.waitForSelector("text=No pudimos confirmar");
    ok("checar ilegible " + cuerpo, true);
    if (cuerpo === "{}") {
      ok("sin salida al principio", !(await texto()).includes("Salir sin confirmar"));
      await pulsar('button:text-is("Comprobar")');
      await p.waitForSelector("text=No pudimos confirmar");
      await pulsar('button:text-is("Comprobar")');
      await p.waitForSelector("text=Salir sin confirmar");
      await pulsar('button:text-is("Salir sin confirmar")');
      const t = await texto();
      ok("salir no niega el registro", t.includes("sin confirmar") && t.includes("Puede que sí") && !t.includes("No se registró"));
    }
    await p.unrouteAll();
  }
  // Atributos y zona que el navegador no conoce.
  await p.goto(p.url());
  ok("sin corrector", (await p.getAttribute("#campo", "autocorrect")) === "off");
  await p.route("**/celular/", async (r) => {
    const o = await r.fetch();
    await r.fulfill({ response: o, body: (await o.text()).replace("America/Mexico_City", "America/No_Existe") });
  });
  await p.goto(p.url());
  ok("zona desconocida no bloquea", await p.locator("#campo").isVisible());
  await p.unrouteAll();

  // Tiempos, con reloj simulado.
  const q = await ctx.newPage();
  await q.clock.install();
  await q.addInitScript(() => {
    const real = window.setInterval;
    window.setInterval = (f, ms) => real(() => { if (!window.apagada) f(); }, ms);
  });
  let cargas = 0;
  let caida = false;
  await q.route("**/identificar/", (r) => r.fulfill({ json: PERSONA }));
  await q.route("**/celular/", async (r) => {
    if (r.request().isNavigationRequest()) { cargas += 1; await r.continue(); } else if (caida) await r.fulfill({ status: 502, body: "x" }); else await r.continue();
  });
  const dentro = () => q.locator("#vista").innerText();
  const llegar = async () => {
    await q.waitForSelector("#campo");
    await q.fill("#campo", "x");
    await pasarCalma(q);
    await q.click('button:text-is("Continuar")');
    await q.waitForSelector(".secundario");
  };
  await q.goto("http://localhost:8001/celular/");
  await llegar();
  await q.clock.runFor(29000);
  ok("a los 29 s sigue", (await dentro()).includes("Persona Ficticia"));
  await q.clock.runFor(2000);
  ok("a los 30 s se cierra", !(await dentro()).includes("Persona Ficticia") && (await q.inputValue("#campo")) === "");
  await llegar();
  // Pantalla apagada: sin tics.
  await q.evaluate(() => { window.apagada = true; });
  await q.clock.fastForward(40000);
  await q.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
  ok("al encender ya no se ve el nombre", !(await dentro()).includes("Persona Ficticia"));
  await q.reload();
  await q.fill("#campo", "nombre a medias");
  await q.clock.runFor(61000);
  ok("el nombre a medias se olvida", (await q.inputValue("#campo")) === "");
  caida = true;
  cargas = 0;
  await q.clock.fastForward(7 * 3600 * 1000);
  await llegar();
  await q.clock.runFor(32000);
  await q.waitForSelector("#campo");
  ok("servidor caído: no recarga", cargas === 0 && !(await dentro()).includes("Persona Ficticia"));
  caida = false;
  await llegar();
  const recarga = q.waitForRequest((x) => x.isNavigationRequest() && x.url().endsWith("/celular/"));
  await q.clock.runFor(32000);
  await recarga;
  await q.waitForSelector("#campo");
  ok("a las 6 h recarga una sola vez " + cargas, cargas === 1);
  await q.close();

  // Sin audio disponible, la confirmación regresa igual.
  const s = await ctx.newPage();
  await s.addInitScript(() => { window.AudioContext = function () { return { state: "running", resume() {}, createOscillator() { throw new Error("x"); } }; }; });
  await s.route("**/identificar/", (r) => r.fulfill({ json: PERSONA }));
  await s.route("**/checar/", (r) => r.fulfill({ json: { tipo: "ENTRADA", hora: "7:02 a.m." } }));
  await s.goto("http://localhost:8001/celular/");
  await s.fill("#campo", "x");
  await calma(s);
  await s.click(".accion");
  await s.waitForSelector(".secundario");
  await calma(s);
  await s.click(".accion");
  await s.waitForSelector(".hecho");
  await s.waitForSelector("#campo", { timeout: 8000 });
  ok("sin audio regresa", true);
  // La cuenta regresiva no se lee en voz alta.
  ok("sin regiones vivas repetidas", (await s.locator('[role="alert"] .cuenta, [role="status"] .cuenta').count()) === 0);
  await s.close();
}

async function instalable({ navegador, ok, estado }) {
  const ctx = await navegador.newContext({ viewport: { width: 412, height: 820 }, storageState: estado });
  const p = await ctx.newPage();
  const raros = [];
  ctx.on("console", (m) => { if (/Content Security Policy|Permissions[- ]Policy/i.test(m.text())) raros.push(m.text().slice(0, 150)); });
  await p.goto("http://localhost:8001/celular/");
  await p.evaluate(() => navigator.serviceWorker.ready);
  await p.waitForFunction(() => navigator.serviceWorker.controller);
  const cdp = await ctx.newCDPSession(p);
  const { installabilityErrors } = await cdp.send("Page.getInstallabilityErrors");
  const propios = installabilityErrors.map((e) => e.errorId).filter((e) => e !== "in-incognito");
  ok("instalable " + propios, propios.length === 0);
  const m = await cdp.send("Page.getAppManifest");
  ok("manifiesto sin errores", m.errors.length === 0 && m.data.includes("Asistencia A&B"));
  const guardado = () => p.evaluate(async () => {
    const r = [];
    for (const c of await caches.keys()) for (const q of await (await caches.open(c)).keys()) r.push(new URL(q.url).pathname);
    return r.sort();
  });
  const esperado = JSON.stringify(["/celular/no-disponible/", "/celular/sin-conexion/", "/static/celular/celular.css", "/static/celular/sin-conexion.js"]);
  // Se usa con normalidad y después se mira qué quedó guardado.
  await p.fill("#campo", "rosa martinez luna");
  await calma(p);
  await p.click(".accion");
  // "Ya registraste" o el botón siguiente, según cuánto lleve la corrida (D-044).
  await p.waitForSelector("text=Rosa Martínez Luna").catch(async (e) => {
    console.error("En pantalla:", (await p.innerText("body")).replace(/\s+/g, " "));
    throw e;
  });
  ok("no guarda nada más", JSON.stringify(await guardado()) === esperado);
  const total = await p.evaluate(async () => {
    let t = "";
    for (const c of await caches.keys()) { const k = await caches.open(c); for (const q of await k.keys()) t += await (await k.match(q)).text(); }
    return t + JSON.stringify(localStorage) + JSON.stringify(sessionStorage) + (await indexedDB.databases()).length;
  });
  ok("sin nombres ni puesto en el celular", !/Rosa|Martínez|Caseta/.test(total));

  await ctx.setOffline(true);
  await p.reload();
  ok("abierta sin señal", (await p.innerText("main")).includes("No se puede registrar en este momento"));
  ok("con su estilo", await p.evaluate(CON_ESTILO));
  await p.screenshot({ path: `${process.env.CAPTURAS}/sin-conexion-pwa.png` });
  await p.click(".accion");
  await p.waitForFunction(() => document.querySelector("#estado").textContent.includes("Todavía no"));
  ok("sin señal sigue avisando", (await p.innerText("main")).includes("Sin conexión"));
  await ctx.setOffline(false);
  await p.waitForSelector("#campo", { timeout: 25000 });
  ok("al volver la señal entra sola", true);

  // La red acepta pero el servidor no contesta bien.
  for (const estadoHttp of [404, 500, 502, 503, 504]) {
    await ctx.route("**/celular/", (r) => r.fulfill({ status: estadoHttp, body: "Bad gateway", contentType: "text/html" }));
    await p.goto("http://localhost:8001/celular/");
    ok("página de " + estadoHttp, (await p.innerText("body")).includes("El sistema no está disponible"));
    await p.click(".accion");
    await p.waitForFunction(() => document.querySelector("#estado").textContent.includes("Todavía no"));
    ok("sigue sin estar " + estadoHttp, true);
    await ctx.unroute("**/celular/");
    await p.click(".accion");
    await p.waitForSelector("#campo", { timeout: 20000 });
    ok("sale de " + estadoHttp, true);
  }
  // VPN caída: la red acepta y nunca contesta, ni la página ni sus archivos.
  await ctx.route("**/*", () => {});
  const antes = Date.now();
  await p.goto("http://localhost:8001/celular/", { waitUntil: "commit", timeout: 40000 });
  await p.waitForFunction(CON_ESTILO, null, { timeout: 12000 });
  const tardo = Date.now() - antes;
  ok("VPN caída: se ve la página en " + tardo + " ms", tardo < 22000 && (await p.innerText("main")).includes("Sin conexión"));
  // Con el ratón: ``click`` de Playwright espera a que se quite aria-disabled.
  const caja = await p.locator(".accion").boundingBox();
  let intentos = 0;
  const contar = (q) => { if (q.url().endsWith("/celular/")) intentos += 1; };
  p.on("request", contar);
  for (let i = 0; i < 10; i += 1) await p.mouse.click(caja.x + 40, caja.y + 40);
  // Barrera: una petición hecha después de los toques. Las peticiones salen en orden,
  // así que cualquier intento de los toques ya se contó cuando llega esta.
  const barrera = p.waitForRequest((q) => q.url().endsWith("/static/barrera-de-prueba"));
  await p.evaluate(() => { fetch("/static/barrera-de-prueba").catch(() => {}); });
  await barrera;
  p.off("request", contar);
  ok("toques repetidos, a lo más un intento: " + intentos, intentos <= 1);
  ok("el botón da señal y no se reinicia", (await p.innerText(".accion")) === "Comprobando…");
  await ctx.unrouteAll();
  await p.waitForSelector("#campo", { timeout: 45000 });
  ok("VPN de vuelta: entra sola", true);
  await p.goto("http://localhost:8001/celular/");
  ok("el admin queda fuera del alcance", await p.evaluate(async () => new URL((await navigator.serviceWorker.ready).scope).pathname === "/celular/"));
  ok("sin violaciones " + [...new Set(raros)], raros.length === 0);
  await ctx.close();

  // Sin service worker (navegador que no lo permite) todo sigue funcionando.
  const sin = await navegador.newContext({ viewport: { width: 412, height: 820 }, storageState: estado });
  await sin.addInitScript(() => { Object.defineProperty(navigator, "serviceWorker", { value: undefined }); });
  const q = await sin.newPage();
  await q.goto("http://localhost:8001/celular/");
  ok("sin service worker funciona", await q.locator("#campo").isVisible());
  await sin.close();
}

(async () => {
  const navegador = await chromium.launch();
  const opciones = {
    viewport: { width: 412, height: 820 }, hasTouch: true, locale: "es-MX", timezoneId: "Asia/Tokyo",
    serviceWorkers: "block", // se prueba aparte: aquí estorba a las rutas simuladas
    permissions: ["geolocation"], geolocation: { latitude: 19.43, longitude: -99.13 },
  };
  const ctx = await navegador.newContext(opciones);
  // Otro contexto con el mismo celular ya activado (misma cookie).
  const contextoAparte = async () => navegador.newContext({ ...opciones, storageState: await ctx.storageState() });
  const p = await ctx.newPage();
  const errores = [];
  p.on("pageerror", (e) => errores.push(String(e)));
  ctx.on("console", (m) => { if (/Content Security Policy|Permissions[- ]Policy/i.test(m.text())) errores.push(m.text().slice(0, 150)); });
  p.on("request", (r) => { if (!r.url().startsWith("http://localhost:8001/")) errores.push("recurso externo " + r.url()); });
  const texto = async () => (await p.locator("#vista").innerText()).replace(/\s+/g, " ");
  const titulo = () => p.locator("#empresa").textContent();
  ultima = () => `${bien} correctas antes de detenerse (la última: ${previa}); fallos: ${mal.join(" | ")}`;
  const foto = (n) => p.screenshot({ path: `${process.env.CAPTURAS}/${n}.png` });
  // Como una persona: deja pasar el momento en que la pantalla ignora toques.
  const pulsar = async (s) => { await calma(p); await p.click(s); };
  const escribir = async (nombre) => {
    await p.waitForSelector("#campo", { timeout: 12000 });
    await p.fill("#campo", nombre);
    await pulsar('button:text-is("Continuar")');
    await p.waitForFunction(() => !document.querySelector("[aria-disabled]"));
  };
  const identificar = async (nombre) => { await p.goto(BASE); await escribir(nombre); };

  // Activación
  await p.goto(BASE);
  ok("sin activar lleva a activar", p.url().endsWith("/celular/activar/"));
  await p.fill("#id_codigo", "22222222");
  await p.click("button");
  ok("código malo", (await p.innerText("body")).includes("no es válido"));
  await foto("activar");
  await p.fill("#id_codigo", process.env.CODIGO.toLowerCase());
  let activaciones = 0;
  p.on("request", (q) => { if (q.method() === "POST" && q.url().endsWith("/activar/")) activaciones += 1; });
  await p.locator("button").dblclick({ noWaitAfter: true });
  await p.waitForSelector("#campo");
  ok("doble toque al activar: un envío", activaciones === 1);
  ok("activado", (await p.innerText(".barra")).includes("Caseta Norte"));
  const galleta = (await ctx.cookies()).find((c) => c.name === "asistencia_celular");
  ok("cookie protegida", galleta.httpOnly && galleta.secure && galleta.sameSite === "Strict" && galleta.path === "/celular/");
  ok("script no ve la cookie", !(await p.evaluate(() => document.cookie)).includes("asistencia_celular"));
  // El celular está en Tokio: la hora debe ser la del puesto.
  const esperada = new Intl.DateTimeFormat("en-US", { timeZone: "America/Mexico_City", hour: "numeric", minute: "2-digit" })
    .format(new Date()).replace(/\s?AM/, " a.m.").replace(/\s?PM/, " p.m.");
  ok("reloj del puesto " + esperada, (await p.innerText("#reloj")) === esperada);

  // Nombre
  await pulsar('button:text-is("Continuar")');
  ok("vacío", (await texto()).includes("Falta tu nombre"));
  await escribir("Rosa Martines");
  ok("no encontrado", (await texto()).includes("No encontramos ese nombre"));
  ok("título neutro sin persona", (await titulo()) === NEUTRO);
  ok("conserva lo escrito", (await p.inputValue("#campo")) === "Rosa Martines");
  await foto("no-encontrado");
  await identificar("ana gomez gomez");
  ok("homónimo sin resolver", (await texto()).includes("Pide ayuda al administrador"));
  await identificar("juan perez lopez");
  ok("homónimo con puesto", (await texto()).includes("Caseta Norte (Vigilancia / Ciudad de prueba, Zona de prueba)"));
  await foto("homonimo");
  await pulsar('button:text-is("No soy yo")');
  ok("no soy yo limpia", (await p.inputValue("#campo")) === "");

  // Entrada con doble toque: una sola petición
  let envios = 0;
  p.on("request", (r) => { if (r.url().endsWith("/checar/")) envios += 1; });
  await identificar("LUNA rosa martinez");
  ok("botón de entrada", (await texto()).includes("Registrar entrada"));
  ok("título con su empresa", (await titulo()) === "Empresa ficticia - " + NEUTRO);
  await foto("entrada");
  await calma(p);
  await p.locator(".accion").dblclick();
  await p.waitForSelector(".hecho");
  ok("confirmada " + esperada.split(" ")[1], /Entrada registrada \d{1,2}:\d\d [ap]\.m\. Rosa Martínez Luna/.test(await texto()));
  ok("una sola petición", envios === 1);
  ok("confirmación con su empresa", (await titulo()) === "Empresa ficticia - " + NEUTRO);
  await foto("confirmada");
  await p.waitForSelector("#campo", { timeout: 8000 });
  ok("regresa solo y limpio", (await p.inputValue("#campo")) === "");
  ok("al regresar, título neutro", (await titulo()) === NEUTRO);
  await escribir("rosa martinez luna");
  ok("ya registrada", /Ya registraste tu entrada a las \d/.test(await texto()));
  ok("ya registrada con su empresa", (await titulo()) === "Empresa ficticia - " + NEUTRO);
  // Duda de verdad, contra el servidor (D-063): ya tiene entrada.
  await pulsar('button:text-is("Tengo una duda")');
  await p.waitForSelector("#campo-duda");
  await p.fill("#campo-duda", "No llegó mi relevo de la tarde");
  await pulsar('button:text-is("Enviar duda")');
  await p.waitForSelector("text=Tu duda se envió", { timeout: 12000 });
  ok("duda enviada al servidor", (await texto()).includes("Rosa Martínez Luna"));
  await foto("duda-enviada");
  // Ya no le quedan tras tres (límite inicial de las reglas).
  for (let i = 0; i < 2; i += 1) {
    await pulsar('button:text-is("Entendido")');
    await escribir("rosa martinez luna");
    await pulsar('button:text-is("Tengo una duda")');
    await p.fill("#campo-duda", "Otra duda número " + (i + 2));
    await pulsar('button:text-is("Enviar duda")');
    await p.waitForSelector("text=Tu duda se envió", { timeout: 12000 });
  }
  await pulsar('button:text-is("Entendido")');
  await escribir("rosa martinez luna");
  await pulsar('button:text-is("Tengo una duda")');
  ok("límite real de 3", (await texto()).includes("Ya enviaste 3 dudas hoy"));
  await foto("ya-registrada");

  // Respuesta perdida: el servidor registra, el celular no se entera
  await identificar("carmen núñez rios");
  // Mismo puesto, otra empresa (D-078): el título es el de la persona.
  ok("otra empresa en el mismo puesto", (await titulo()) === "Shalom & Hijos - " + NEUTRO);
  let perdidas = 0;
  const ids = [];
  await p.route("**/checar/", async (ruta) => {
    ids.push(ruta.request().postDataJSON().id_solicitud);
    if (perdidas++ === 0) { await ruta.fetch(); await ruta.abort("connectionreset"); } else await ruta.continue();
  });
  await pulsar(".accion");
  await p.waitForSelector("text=No pudimos confirmar tu registro");
  ok("sin respuesta conserva su empresa", (await titulo()) === "Shalom & Hijos - " + NEUTRO);
  await foto("sin-respuesta");
  await pulsar('button:text-is("Comprobar")');
  await p.waitForSelector(".hecho");
  ok("comprobada con la misma solicitud", ids.length === 2 && ids[0] === ids[1]);
  ok("no se duplicó", (await texto()).includes("Entrada registrada"));
  await p.unroute("**/checar/");

  // Error 500 sin JSON: no se afirma nada
  await identificar("pedro solis vega");
  await p.route("**/checar/", (r) => r.fulfill({ status: 502, contentType: "text/html", body: "<h1>Bad gateway</h1>" }));
  await pulsar(".accion");
  await p.waitForSelector("text=No pudimos confirmar tu registro");
  ok("502 no afirma", true);
  await p.unroute("**/checar/");
  await p.evaluate(() => window.dispatchEvent(new Event("online")));
  await p.waitForSelector(".hecho");
  ok("al volver la señal se comprueba sola", true);

  // Sin conexión antes de enviar
  await identificar("jose guadalupe hernandez de la cruz");
  await ctx.setOffline(true);
  envios = 0;
  await pulsar(".accion");
  await p.waitForSelector("text=Sin conexión: no se registró");
  ok("sin red no envía", envios === 0);
  await foto("sin-conexion");
  await ctx.setOffline(false);
  ok("sin red dice de quién", (await texto()).includes("José Guadalupe"));
  await pulsar('button:text-is("Intentar otra vez")');
  ok("vuelve al botón con No soy yo", (await texto()).includes("No soy yo") && envios === 0);
  await pulsar(".accion");
  await p.waitForSelector(".hecho");
  ok("al reintentar registra", (await texto()).includes("Entrada registrada"));

  // Errores simulados del servidor
  for (const [error, frase] of [["ficha_invalida", "Escribe tu nombre otra vez"], ["pantalla_desactualizada", "Revisa tu registro"],
    ["demasiado_pronto", "Revisa tu registro"], ["empleado_no_activo", "no está activo"], ["jornada_inconsistente", "necesitan revisión"],
    ["no_autorizado", "Este celular no está activado"], ["fallo", "No se pudo registrar"], ["otro", "No se pudo registrar"]]) {
    await p.route("**/identificar/", (r) => r.fulfill({ status: 422, json: { error } }));
    await identificar("x");
    ok("error " + error, (await texto()).includes(frase));
    ok("error " + error + " título neutro", (await titulo()) === NEUTRO);
    await p.unroute("**/identificar/");
  }
  await p.route("**/identificar/", (r) => r.fulfill({ status: 429, json: { error: "demasiados_intentos", minutos: 2 } }));
  await identificar("x");
  ok("espera", (await texto()).includes("Espera hasta 2 minutos"));
  await p.unroute("**/identificar/");
  await p.route("**/identificar/", (r) => r.fulfill({ status: 200, json: { nombre: "<img src=x onerror=alert(1)>", ficha: "f", empresa: "<i>A&B</i>", puesto: "<b>x</b>", siguiente: "ENTRADA", reciente: null, duda: null } }));
  await identificar("x");
  ok("nombre hostil como texto", (await p.locator("#vista img, #vista b").count()) === 0 && (await texto()).includes("<img"));
  ok("empresa hostil como texto", (await p.locator(".titulo i").count()) === 0 && (await titulo()) === "<i>A&B</i> - " + NEUTRO);
  await p.unroute("**/identificar/");
  // Un error al checar, con la persona a la vista: el título vuelve a neutro.
  await p.route("**/identificar/", (r) => r.fulfill({ json: PERSONA }));
  await p.route("**/checar/", (r) => r.fulfill({ status: 422, json: { error: "ficha_invalida" } }));
  await identificar("x");
  ok("botón simulado con su empresa", (await titulo()) === "Empresa ficticia - " + NEUTRO);
  await pulsar(".accion");
  await p.waitForSelector("text=Escribe tu nombre otra vez");
  ok("error al checar: título neutro", (await titulo()) === NEUTRO);
  await p.unrouteAll();
  // Respuesta sin empresa, vacía o de otro tipo: no se confía en ella.
  for (const empresa of [undefined, "", 5, null]) {
    await p.route("**/identificar/", (r) => r.fulfill({ json: { ...PERSONA, empresa } }));
    await identificar("x");
    ok("empresa inválida " + empresa, (await texto()).includes("No se pudo registrar") && (await titulo()) === NEUTRO);
    await p.unroute("**/identificar/");
  }

  // Todas las acciones y tamaños: botón, campo y "No soy yo" siempre a la vista
  for (const [w, h] of [[320, 568], [360, 640], [412, 820], [360, 330], [320, 300], [206, 410], [180, 320], [640, 360], [277, 492], [250, 481]]) {
    await p.setViewportSize({ width: w, height: h });
    for (const tipo of [null, "ENTRADA", "SALIDA_COMIDA", "REGRESO_COMIDA", "SALIDA"]) {
      await p.route("**/identificar/", (r) => r.fulfill(tipo
        ? { json: { nombre: "José Guadalupe Hernández de la Cruz", ficha: "f", empresa: "Servicios Integrales de Limpieza y Mantenimiento del Sureste", puesto: "Caseta Norte (Vigilancia / Ciudad de prueba, Zona de prueba)", siguiente: tipo, reciente: null, duda: tipo === "ENTRADA" ? null : PERMISO } }
        : { status: 422, json: { error: "nombre_no_encontrado" } }));
      await identificar("x");
      const m = await p.evaluate(() => {
        const c = document.querySelector(".celular").getBoundingClientRect();
        const caja = (e) => e.getBoundingClientRect();
        const a = caja(document.querySelector(".accion"));
        const campo = document.querySelector("#campo") || document.querySelector(".secundario");
        const r = caja(campo);
        return { ancho: document.documentElement.scrollWidth <= innerWidth, boton: a.top < c.bottom - 20 && a.height >= 48, campo: r.bottom <= a.top + 1 && r.top >= c.top && r.bottom <= c.bottom + 1 };
      });
      ok(`${w}x${h} ${tipo} ancho`, m.ancho);
      ok(`${w}x${h} ${tipo} botón`, m.boton);
      ok(`${w}x${h} ${tipo} a la vista`, m.campo);
      if ((w === 320 && h === 568) || w === 206 || w === 180 || h === 360) await foto(`t${w}x${h}-${tipo}`);
      await p.unroute("**/identificar/");
    }
    // Confirmación: nada recortado sin poder desplazarlo.
    await p.route("**/identificar/", (r) => r.fulfill({ json: PERSONA }));
    await p.route("**/checar/", (r) => r.fulfill({ json: { tipo: "REGRESO_COMIDA", hora: "12:00 p.m." } }));
    await identificar("x");
    await pulsar(".accion");
    await p.waitForSelector(".hecho");
    await p.waitForFunction(() => document.getAnimations().every((a) => a.playState !== "running")); // el sello de la hora
    const m = await p.evaluate(() => {
      const d = document.querySelector(".hecho");
      d.scrollTop = 0;
      const dentro = [...d.children].every((x) => { const z = document.createRange(); z.selectNodeContents(x); const r = z.getBoundingClientRect(); return r.left >= -1 && r.right <= innerWidth + 1; });
      return dentro && d.querySelector("h1").getBoundingClientRect().top >= d.getBoundingClientRect().top - 1;
    });
    ok(`${w}x${h} confirmación completa`, m);
    // "Salir sin confirmar" no queda tapado por "Comprobar".
    await p.route("**/checar/", (r) => r.abort());
    await identificar("x");
    await pulsar(".accion");
    for (let i = 0; i < 2; i += 1) { await p.waitForSelector("text=No pudimos"); await pulsar('button:text-is("Comprobar")'); }
    await p.waitForSelector("text=Salir sin confirmar");
    ok(`${w}x${h} salida sin tapar`, await p.evaluate(() => {
      const z = document.querySelector(".secundario").getBoundingClientRect();
      const a = document.querySelector(".accion").getBoundingClientRect();
      return z.bottom <= a.top + 1;
    }));
    if (w === 206) await foto("zoom-confirmacion");
    await p.unrouteAll();
  }
  await p.setViewportSize({ width: 412, height: 820 });
  await extras({ p, ok, identificar, pulsar, texto, ctx, contextoAparte });
  await dudas({ p, ok, identificar, pulsar, texto, titulo });
  await instalable({ navegador, ok, estado: await ctx.storageState() });
  ok("sin errores de página " + [...new Set(errores)], errores.length === 0);
  await navegador.close();
  console.log(`${bien} comprobaciones correctas; fallos: ${mal.length}`);
  for (const m of mal) console.log("  FALLO:", m);
  process.exit(mal.length ? 1 : 0);
})().catch((e) => { console.error(String(e).slice(0, 300)); console.error(ultima()); process.exit(1); });
