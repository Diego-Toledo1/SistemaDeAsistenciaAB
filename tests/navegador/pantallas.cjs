// Flujo del empleado en un navegador real. Lo corre correr.sh.
const { chromium } = require("playwright");

const BASE = "http://localhost:8001/celular/";
let bien = 0;
let ultima = () => "";
const mal = [];
const ok = (nombre, condicion) => { if (condicion) bien += 1; else mal.push(nombre); };

const PERSONA = { nombre: "Persona Ficticia", ficha: "f", puesto: null, siguiente: "ENTRADA", reciente: null };
const pausa = (ms) => new Promise((f) => setTimeout(f, ms));

async function extras({ p, ok, identificar, pulsar, texto, ctx }) {
  // Doble toque en "Continuar" con distintas demoras: nunca registra sin ver el nombre.
  for (const [demora, separacion] of [[0, 60], [30, 150], [100, 250], [200, 300], [400, 600]]) {
    let envios = 0;
    await p.route("**/identificar/", async (r) => { await pausa(demora); await r.fulfill({ json: PERSONA }); });
    await p.route("**/checar/", async (r) => { envios += 1; await r.fulfill({ json: { tipo: "ENTRADA", hora: "7:02 a.m." } }); });
    await p.goto(p.url());
    await p.fill("#campo", "x");
    await p.waitForTimeout(850);
    await p.mouse.click(206, 780);
    await p.waitForTimeout(separacion);
    await p.mouse.click(206, 780);
    await p.waitForTimeout(demora + 300);
    ok(`doble toque ${demora}/${separacion}`, envios === 0 && (await texto()).includes("No soy yo"));
    await p.unrouteAll();
  }
  {
    // Toques seguidos mientras busca.
    let envios = 0;
    await p.route("**/identificar/", async (r) => { await pausa(1500); await r.fulfill({ json: PERSONA }); });
    await p.route("**/checar/", async (r) => { envios += 1; await r.abort(); });
    await p.goto(p.url());
    await p.fill("#campo", "x");
    await p.waitForTimeout(850);
    for (let i = 0; i < 14; i += 1) { await p.mouse.click(206, 780); await p.waitForTimeout(250); }
    ok("toques seguidos no registran", envios === 0 && (await texto()).includes("No soy yo"));
    await p.waitForTimeout(850);
    await p.keyboard.press("Tab");
    await p.unrouteAll();
  }
  // Pulsación que empieza antes de cambiar la pantalla y termina después.
  {
    let envios = 0;
    await p.route("**/identificar/", async (r) => { await pausa(400); await r.fulfill({ json: PERSONA }); });
    await p.route("**/checar/", async (r) => { envios += 1; await r.fulfill({ json: { tipo: "ENTRADA", hora: "7:02 a.m." } }); });
    await p.goto(p.url());
    await p.fill("#campo", "x");
    await p.waitForTimeout(850);
    await p.keyboard.press("Enter");
    await p.mouse.move(206, 780);
    await p.mouse.down();
    await p.waitForSelector(".secundario");
    await p.waitForTimeout(1000);
    await p.mouse.up();
    await p.locator(".accion").evaluate((b) => b.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail: 1 })));
    ok("pulsación que cruza el cambio", envios === 0);
    // Clic de un servicio de accesibilidad: sin dedo, pasada la calma.
    await identificar("x");
    await p.waitForTimeout(850);
    ok("botón ya sin atenuar", !(await p.locator("#vista.calma").count()));
    await p.locator(".accion").evaluate((b) => b.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, detail: 1 })));
    await p.waitForSelector(".hecho");
    ok("clic sin dedo funciona", envios === 1);
    await p.unrouteAll();
  }
  // Enter sostenido tampoco.
  {
    let envios = 0;
    await p.route("**/identificar/", (r) => r.fulfill({ json: PERSONA }));
    await p.route("**/checar/", async (r) => { envios += 1; await r.abort(); });
    await p.goto(p.url());
    await p.fill("#campo", "x");
    await p.waitForTimeout(850);
    await p.keyboard.press("Enter");
    await p.waitForSelector(".secundario");
    await p.locator(".accion").focus();
    await p.keyboard.press("Enter");
    await p.waitForTimeout(200);
    ok("Enter repetido no registra", envios === 0);
    await p.unrouteAll();
  }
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
    await q.clock.runFor(900);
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
  await q.clock.runFor(32000);
  await q.waitForFunction(() => document.querySelector("#campo"));
  for (let i = 0; i < 20 && cargas === 0; i += 1) await pausa(100);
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
  await s.waitForTimeout(850);
  await s.click(".accion");
  await s.waitForSelector(".secundario");
  await s.waitForTimeout(850);
  await s.click(".accion");
  await s.waitForSelector(".hecho");
  await s.waitForSelector("#campo", { timeout: 8000 });
  ok("sin audio regresa", true);
  // La cuenta regresiva no se lee en voz alta.
  ok("sin regiones vivas repetidas", (await s.locator('[role="alert"] .cuenta, [role="status"] .cuenta').count()) === 0);
  await s.close();
}

(async () => {
  const navegador = await chromium.launch();
  const ctx = await navegador.newContext({
    viewport: { width: 412, height: 820 }, hasTouch: true, locale: "es-MX", timezoneId: "Asia/Tokyo",
    permissions: ["geolocation"], geolocation: { latitude: 19.43, longitude: -99.13 },
  });
  const p = await ctx.newPage();
  const errores = [];
  p.on("pageerror", (e) => errores.push(String(e)));
  p.on("request", (r) => { if (!r.url().startsWith("http://localhost:8001/")) errores.push("recurso externo " + r.url()); });
  const texto = async () => (await p.locator("#vista").innerText()).replace(/\s+/g, " ");
  ultima = () => `${bien} correctas antes de detenerse; fallos: ${mal.join(" | ")}`;
  const foto = (n) => p.screenshot({ path: `${process.env.CAPTURAS}/${n}.png` });
  // Como una persona: deja pasar el momento en que la pantalla ignora toques.
  const pulsar = async (s) => { await p.waitForTimeout(850); await p.click(s); };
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
  ok("conserva lo escrito", (await p.inputValue("#campo")) === "Rosa Martines");
  await foto("no-encontrado");
  await identificar("ana gomez gomez");
  ok("homónimo sin resolver", (await texto()).includes("Pide ayuda al administrador"));
  await identificar("juan perez lopez");
  ok("homónimo con puesto", (await texto()).includes("Caseta Norte (Empresa ficticia / Vigilancia)"));
  await foto("homonimo");
  await pulsar('button:text-is("No soy yo")');
  ok("no soy yo limpia", (await p.inputValue("#campo")) === "");

  // Entrada con doble toque: una sola petición
  let envios = 0;
  p.on("request", (r) => { if (r.url().endsWith("/checar/")) envios += 1; });
  await identificar("LUNA rosa martinez");
  ok("botón de entrada", (await texto()).includes("Registrar entrada"));
  await foto("entrada");
  await p.waitForTimeout(850);
  await p.locator(".accion").dblclick();
  await p.waitForSelector(".hecho");
  ok("confirmada " + esperada.split(" ")[1], /Entrada registrada \d{1,2}:\d\d [ap]\.m\. Rosa Martínez Luna/.test(await texto()));
  ok("una sola petición", envios === 1);
  await foto("confirmada");
  await p.waitForSelector("#campo", { timeout: 8000 });
  ok("regresa solo y limpio", (await p.inputValue("#campo")) === "");
  await escribir("rosa martinez luna");
  ok("ya registrada", /Ya registraste tu entrada a las \d/.test(await texto()));
  await foto("ya-registrada");

  // Respuesta perdida: el servidor registra, el celular no se entera
  await identificar("carmen núñez rios");
  let perdidas = 0;
  const ids = [];
  await p.route("**/checar/", async (ruta) => {
    ids.push(ruta.request().postDataJSON().id_solicitud);
    if (perdidas++ === 0) { await ruta.fetch(); await ruta.abort("connectionreset"); } else await ruta.continue();
  });
  await pulsar(".accion");
  await p.waitForSelector("text=No pudimos confirmar tu registro");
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
    await p.unroute("**/identificar/");
  }
  await p.route("**/identificar/", (r) => r.fulfill({ status: 429, json: { error: "demasiados_intentos", minutos: 2 } }));
  await identificar("x");
  ok("espera", (await texto()).includes("Espera hasta 2 minutos"));
  await p.unroute("**/identificar/");
  await p.route("**/identificar/", (r) => r.fulfill({ status: 200, json: { nombre: "<img src=x onerror=alert(1)>", ficha: "f", puesto: "<b>x</b>", siguiente: "ENTRADA", reciente: null } }));
  await identificar("x");
  ok("nombre hostil como texto", (await p.locator("#vista img, #vista b").count()) === 0 && (await texto()).includes("<img"));
  await p.unroute("**/identificar/");

  // Todas las acciones y tamaños: botón, campo y "No soy yo" siempre a la vista
  for (const [w, h] of [[320, 568], [360, 640], [412, 820], [360, 330], [320, 300], [206, 410], [180, 320], [640, 360], [277, 492], [250, 481]]) {
    await p.setViewportSize({ width: w, height: h });
    for (const tipo of [null, "ENTRADA", "SALIDA_COMIDA", "REGRESO_COMIDA", "SALIDA"]) {
      await p.route("**/identificar/", (r) => r.fulfill(tipo
        ? { json: { nombre: "José Guadalupe Hernández de la Cruz", ficha: "f", puesto: "Caseta Norte (Empresa ficticia / Vigilancia)", siguiente: tipo, reciente: null } }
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
    await p.waitForTimeout(450);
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
  await extras({ p, ok, identificar, pulsar, texto, ctx });
  ok("sin errores de página " + errores, errores.length === 0);
  await navegador.close();
  console.log(`${bien} comprobaciones correctas; fallos: ${mal.length}`);
  for (const m of mal) console.log("  FALLO:", m);
  process.exit(mal.length ? 1 : 0);
})().catch((e) => { console.error(String(e).slice(0, 300)); console.error(ultima()); process.exit(1); });
