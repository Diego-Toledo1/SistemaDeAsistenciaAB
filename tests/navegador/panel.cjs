// Base del panel en un navegador real (parte 3). Lo corre correr.sh.
const { chromium } = require("playwright");

const BASE = "http://localhost:8001/panel/";
const SESION = process.env.SESION_PANEL;
const CAPTURAS = process.env.CAPTURAS || ".ui-check";
let bien = 0;
const mal = [];
const ok = (nombre, condicion) => { if (condicion) bien += 1; else mal.push(nombre); };

(async () => {
  const navegador = await chromium.launch();
  const errores = [];
  const nueva = async (opciones) => {
    const ctx = await navegador.newContext(opciones);
    // Como la pone Django: para todo el sitio, no solo para /panel/.
    await ctx.addCookies([{ name: "sessionid", value: SESION, domain: "localhost", path: "/" }]);
    const p = await ctx.newPage();
    p.on("console", (m) => { if (m.type() === "error" || /Content Security Policy/i.test(m.text())) errores.push(m.text()); });
    p.on("pageerror", (e) => errores.push(e.message));
    return p;
  };

  for (const [ancho, alto] of [[375, 740], [820, 1100], [1366, 850]]) {
    for (const esquema of ["light", "dark"]) {
      const p = await nueva({ viewport: { width: ancho, height: alto }, colorScheme: esquema });
      await p.goto(BASE);
      ok(`carga ${ancho} ${esquema}`, (await p.locator("h1").innerText()) === "Hoy");
      const desborde = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      ok(`sin desborde ${ancho} ${esquema}`, desborde <= 0);
      const fondo = await p.evaluate(() => getComputedStyle(document.body).backgroundColor);
      ok(`modo del equipo ${ancho} ${esquema}`, esquema === "dark" ? fondo === "rgb(25, 27, 31)" : fondo === "rgb(241, 242, 244)");
      const menu = await p.evaluate(() => { const l = document.getElementById("lado"); return l.scrollWidth - l.clientWidth; });
      ok(`menú sin desborde ${ancho} ${esquema}`, menu <= 0);
      await p.waitForTimeout(350); // termina la animación de entrada antes de la captura
      await p.screenshot({ path: `${CAPTURAS}/panel-${ancho}-${esquema}.png`, fullPage: true });
      await p.close();
    }
  }

  // Modo elegido: se aplica, se recuerda y gana sobre el del equipo.
  {
    const p = await nueva({ viewport: { width: 1366, height: 850 }, colorScheme: "light" });
    await p.goto(BASE);
    await p.selectOption("#modo", "oscuro");
    await p.waitForTimeout(400); // el fondo cambia con una transición de 0.25 s
    ok("cambia a oscuro", (await p.evaluate(() => getComputedStyle(document.body).backgroundColor)) === "rgb(25, 27, 31)");
    await p.reload();
    ok("recuerda oscuro", (await p.locator("#modo").inputValue()) === "oscuro");
    ok("oscuro desde el inicio", (await p.evaluate(() => document.documentElement.dataset.modo)) === "oscuro");
    await p.selectOption("#modo", "auto");
    await p.reload();
    ok("vuelve a automático", (await p.evaluate(() => document.documentElement.dataset.modo)) === undefined);
    // Teclado: saltar al contenido y foco visible.
    await p.keyboard.press("Tab");
    ok("primero el salto", (await p.evaluate(() => document.activeElement.className)) === "saltar");
    await p.keyboard.press("Enter");
    ok("salto al contenido", (await p.evaluate(() => document.activeElement.id)) === "contenido");
    const pronto = p.locator(".pronto").first();
    ok("pendientes sin enlace", (await pronto.evaluate((e) => e.tagName)) === "SPAN");
    await p.close();
  }

  // Menú en celular: abre, Esc cierra y regresa el foco.
  {
    const p = await nueva({ viewport: { width: 375, height: 740 }, reducedMotion: "reduce" });
    await p.goto(BASE);
    ok("menú oculto al inicio", !(await p.locator(".lado a").first().isVisible()));
    await p.click("#abrir");
    ok("menú abierto", await p.locator(".lado a").first().isVisible());
    ok("aria-expanded", (await p.getAttribute("#abrir", "aria-expanded")) === "true");
    ok("contenido inerte con el menú abierto", await p.evaluate(() => document.querySelector(".columna").inert));
    await p.keyboard.press("Escape");
    await p.waitForTimeout(50);
    ok("Esc cierra", !(await p.locator(".lado a").first().isVisible()));
    ok("foco regresa", (await p.evaluate(() => document.activeElement.id)) === "abrir");
    ok("contenido activo al cerrar", !(await p.evaluate(() => document.querySelector(".columna").inert)));
    await p.click("#abrir");
    await p.click("#velo", { position: { x: 360, y: 400 } });
    ok("velo cierra", !(await p.locator(".lado a").first().isVisible()));
    await p.close();
  }

  // Salir: cierra la sesión; el panel ya no se muestra y no revela la ruta del admin.
  {
    const p = await nueva({ viewport: { width: 1366, height: 850 } });
    await p.goto(BASE);
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Salir')")]);
    // La página 404 de desarrollo (DEBUG) trae estilos incrustados: sus avisos no cuentan.
    const previos = errores.length;
    const r = await p.goto(BASE);
    errores.length = previos;
    ok("después de salir, 404", r.status() === 404 && p.url() === BASE);
    await p.close();
  }

  ok("sin errores ni bloqueos de CSP", errores.length === 0);
  await navegador.close();
  if (errores.length) console.log("Errores:", errores);
  if (mal.length) { console.log("Fallos:", mal); }
  console.log(`Panel: ${bien} comprobaciones correctas; fallos: ${mal.length}`);
  process.exit(mal.length ? 1 : 0);
})();
