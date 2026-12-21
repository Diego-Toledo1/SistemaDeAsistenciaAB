// Base del panel en un navegador real (parte 3). Lo corre correr.sh.
const { chromium } = require("playwright");

const BASE = "http://localhost:8001/panel/";
const SESION = process.env.SESION_PANEL;
const EMPLEADO = process.env.EMPLEADO_PANEL;
const FECHA = process.env.FECHA_PANEL;
const PAGINAS = [
  ["inicio", "", "Hoy"],
  ["resumenes", "resumenes/", "Resúmenes"],
  ["resumenes-mes", "resumenes/?vista=mes", "Resúmenes"],
  ["empleados", "empleados/", "Empleados"],
  ["asistencia", "asistencia/", "Asistencia"],
  ["empleado", `empleados/${EMPLEADO}/`, "Amparo Panel Ficticia"],
  ["vacaciones", `empleados/${EMPLEADO}/vacaciones/`, "Registrar vacaciones"],
  ["corregir", `empleados/${EMPLEADO}/corregir/?fecha=${FECHA}`, "Corregir checada"],
  ["manual", `manual/?empleado=${EMPLEADO}`, "Registro manual"],
  ["incidencias", "incidencias/", "Incidencias"],
  ["mensajes", "mensajes/", "Mensajes"],
  ["catalogos", "catalogos/", "Catálogos"],
  ["alta", "empleados/alta/", "Dar de alta"],
  ["importar", "empleados/importar/", "Importar empleados desde Excel"],
  ["datos", `empleados/${EMPLEADO}/datos/`, "Editar datos"],
  ["sin-registrar", `asistencia/?fecha=${FECHA}&estado=SIN_REGISTRAR`, "Asistencia"],
  ["falta", `empleados/${EMPLEADO}/falta/?fecha=${FECHA}&accion=marcar`, "Marcar falta"],
  ["horarios", "horarios/", "Horarios"],
  ["horario-nuevo", "horarios/nuevo/", "Agregar horario"],
  ["cambiar-horario", `empleados/${EMPLEADO}/horario/`, "Cambiar horario"],
  ["celulares", "celulares/", "Celulares"],
  ["celular-codigo", "celulares/codigo/", "Generar código de activación"],
  ["reglas", "reglas/", "Reglas"],
  ["reglas-nueva", "reglas/nueva/", "Cambiar reglas"],
  ["reportes", "reportes/", "Reportes"],
  ["bitacora", "bitacora/", "Bitácora"],
  ["administradores", "administradores/", "Administradores"],
];
// Un día sin checadas de Amparo (las sembradas son de los últimos 14 días).
const SIN_CHECADAS = new Date(Date.parse(FECHA + "T12:00:00Z") - 20 * 86400000).toISOString().slice(0, 10);
const CAPTURAS = process.env.CAPTURAS || ".ui-check";
let bien = 0;
const mal = [];
const ok = (nombre, condicion) => { if (condicion) bien += 1; else mal.push(nombre); };
// Espera una condición; si no llega, cuenta como fallo con el motivo (no se descarta).
const llega = async (nombre, espera) => {
  try { await espera; ok(nombre, true); } catch (e) { console.log(`${nombre}: ${String(e).split("\n")[0]}`); ok(nombre, false); }
};
// Tono del fondo de la página (luminancia relativa, 0 negro a 1 blanco) y contraste
// del texto contra el fondo (WCAG). Se comprueba la intención, no el color exacto.
const TONO = () => {
  const canal = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
  const lum = (css) => {
    const [r, g, b, a = 1] = css.match(/[\d.]+/g).map(Number);
    return a < 1 ? NaN : 0.2126 * canal(r) + 0.7152 * canal(g) + 0.0722 * canal(b);
  };
  const e = getComputedStyle(document.body);
  const f = lum(e.backgroundColor);
  const t = lum(e.color);
  return { fondo: f, contraste: (Math.max(f, t) + 0.05) / (Math.min(f, t) + 0.05) };
};
const OSCURO = (x) => x.fondo < 0.2 && x.contraste >= 4.5;
const CLARO = (x) => x.fondo > 0.6 && x.contraste >= 4.5;
// Sin animaciones ni transiciones en curso (las que se repiten sin fin no cuentan).
const QUIETA = () => document.getAnimations().every((a) => a.playState !== "running" || a.effect.getTiming().iterations === Infinity);

(async () => {
  const navegador = await chromium.launch();
  const errores = [];
  const nueva = async (opciones) => {
    const ctx = await navegador.newContext(opciones);
    // Como la pone Django: para todo el sitio, no solo para /panel/.
    await ctx.addCookies([{ name: "sessionid", value: SESION, domain: "localhost", path: "/" }]);
    const p = await ctx.newPage();
    // ``p.esperado``: un aviso concreto que una prueba anuncia antes de provocarlo.
    p.on("console", (m) => {
      if (p.esperado && p.esperado(m.text())) return;
      if (m.type() === "error" || /Content Security Policy/i.test(m.text())) errores.push(m.text());
    });
    p.on("pageerror", (e) => errores.push(e.message));
    return p;
  };

  for (const [ancho, alto] of [[375, 740], [820, 1100], [1366, 850]]) {
    for (const esquema of ["light", "dark"]) {
      const p = await nueva({ viewport: { width: ancho, height: alto }, colorScheme: esquema });
      for (const [nombre, ruta, titulo] of PAGINAS) {
        const r = await p.goto(BASE + ruta);
        const id = `${nombre} ${ancho} ${esquema}`;
        ok(`carga ${id}`, r.status() === 200 && (await p.locator("h1").innerText()) === titulo);
        const desborde = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
        ok(`sin desborde ${id}`, desborde <= 0);
        const tono = await p.evaluate(TONO);
        ok(`modo del equipo ${id}`, esquema === "dark" ? OSCURO(tono) : CLARO(tono));
        const menu = await p.evaluate(() => { const l = document.getElementById("lado"); return l.scrollWidth - l.clientWidth; });
        ok(`menú sin desborde ${id}`, menu <= 0);
        // Las gráficas y barras se ven (la CSP no bloqueó sus colores): ninguna queda
        // con el relleno que SVG pone cuando la hoja de estilos no le da color.
        const pintadas = await p.evaluate(() => {
          const svg = document.body.appendChild(document.createElementNS("http://www.w3.org/2000/svg", "svg"));
          const base = getComputedStyle(svg.appendChild(document.createElementNS("http://www.w3.org/2000/svg", "rect"))).fill;
          svg.remove();
          return [...document.querySelectorAll("svg rect[class^='c-'], svg.jornada rect")]
            .filter((r) => r.getBoundingClientRect().width > 0).every((r) => getComputedStyle(r).fill !== base);
        });
        ok(`colores de gráficas ${id}`, pintadas);
        await p.screenshot({ path: `${CAPTURAS}/panel-${nombre}-${ancho}-${esquema}.png`, fullPage: true, animations: "disabled" });
      }
      await p.close();
    }
  }

  // Filtros, enlaces de las gráficas y navegación entre pantallas.
  {
    const p = await nueva({ viewport: { width: 1366, height: 850 } });
    await p.goto(BASE + "empleados/");
    const filas = () => p.locator("tbody tr").count();
    ok("lista de empleados", (await filas()) >= 6);
    await p.fill("#f-nombre", "amparo");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Filtrar')")]);
    ok("filtro por nombre", (await filas()) === 1 && p.url().includes("nombre=amparo"));
    await Promise.all([p.waitForNavigation(), p.click("a.nombre")]);
    ok("abre la ficha", (await p.locator("h1").innerText()) === "Amparo Panel Ficticia");
    ok("calendario del mes", (await p.locator(".mes .dia").count()) >= 28);
    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Mes anterior')")]);
    ok("mes anterior", p.url().includes("mes="));
    await p.goto(BASE + "asistencia/?estado=ERROR&nombre=panel");
    ok("filtro por estado", (await filas()) === 1 && (await p.locator("tbody").innerText()).includes("Fermín"));
    await p.goto(BASE);
    const columna = p.locator(".col-svg a").first();
    ok("gráfica con enlaces", (await columna.count()) === 1);
    await Promise.all([p.waitForNavigation(), columna.click()]);
    ok("columna lleva a asistencia", p.url().includes("/asistencia/?fecha="));
    await p.goto(BASE);
    await Promise.all([p.waitForNavigation(), p.click(".leyenda a >> nth=0")]);
    ok("leyenda lleva a asistencia", p.url().includes("/asistencia/?estado="));
    await p.close();
  }

  // Resúmenes (D-153): desde el Inicio, pestaña Mes, semana anterior, filtro y ficha.
  {
    const p = await nueva({ viewport: { width: 375, height: 740 } });
    await p.goto(BASE);
    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Ver resúmenes')")]);
    ok("resúmenes: desde el inicio", (await p.locator("h1").innerText()) === "Resúmenes");
    await Promise.all([p.waitForNavigation(), p.click(".pestanas a:has-text('Mes')")]);
    ok("resúmenes: pestaña mes", (await p.locator(".pestanas a[aria-current]").innerText()) === "Mes");
    await Promise.all([p.waitForNavigation(), p.click(".pestanas a:has-text('Semana')")]);
    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Semana anterior')")]);
    ok("resúmenes: semana anterior completa", (await p.locator("section[aria-labelledby='t-periodo'] header").innerText()).includes("Periodo completo"));
    // La siguiente ya es la de hoy: un solo botón para volver.
    ok("resúmenes: ofrece volver", (await p.locator("a:has-text('Semana siguiente')").count()) === 1 && (await p.locator("a:has-text('Esta semana')").count()) === 0);
    ok("resúmenes: números con comparación", (await p.locator(".datos.resumen dd .sub").count()) === 10);
    ok("resúmenes: gráfica por día", (await p.locator("svg.col-svg[aria-label='Asistencia por día'] a").count()) >= 1);
    ok("resúmenes sin desborde 375", (await p.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);
    await p.screenshot({ path: `${CAPTURAS}/panel-resumenes-semana-anterior-375-light.png`, fullPage: true, animations: "disabled" });
    const semana = await p.locator("#t-periodo").innerText();
    await p.selectOption("#f-tipo", { label: "Guardia" });
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Filtrar')")]);
    ok("resúmenes: el filtro conserva la semana", (await p.locator("#t-periodo").innerText()) === semana && /tipo=GUARDIA/.test(p.url()));
    // Selector de empresa de la barra de arriba (D-161): vuelve a la misma pantalla y lo dice.
    const conFiltro = p.url();
    await p.selectOption("#empresa-panel", { label: "Empresa del panel" });
    await Promise.all([p.waitForNavigation(), p.click(".empresa-panel button")]);
    ok("empresa: vuelve a la misma pantalla", p.url() === conFiltro);
    ok("empresa: se ve en la barra lateral", (await p.locator(".marca small").textContent()).trim() === "Empresa del panel");
    ok("empresa: sin desborde 375", (await p.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);
    await p.screenshot({ path: `${CAPTURAS}/panel-empresa-375-light.png`, fullPage: false, animations: "disabled" });
    await p.selectOption("#empresa-panel", { label: "Todas las empresas" });
    await Promise.all([p.waitForNavigation(), p.click(".empresa-panel button")]);
    ok("empresa: todas", (await p.locator(".marca small").textContent()).trim() === "Todas las empresas");
    const persona = p.locator("section[aria-labelledby='t-revisar'] a.nombre").first();
    ok("resúmenes: personas a revisar", (await persona.count()) === 1);
    const nombre = await persona.innerText();
    await Promise.all([p.waitForNavigation(), persona.click()]);
    ok("resúmenes: lleva a la ficha", (await p.locator("h1").innerText()) === nombre);
    await p.close();
  }

  // Parte 5a: registrar y cancelar vacaciones, y corregir una checada.
  {
    const p = await nueva({ viewport: { width: 1366, height: 850 } });
    await p.goto(BASE + `empleados/${EMPLEADO}/`);
    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Registrar vacaciones')")]);
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Guardar vacaciones')")]);
    ok("vacaciones vacías marcan error", (await p.locator("[aria-invalid='true']").count()) === 2);
    await p.fill("#id_primer_dia", "2099-01-05");
    await p.fill("#id_ultimo_dia", "2099-01-09");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Guardar vacaciones')")]);
    ok("vacaciones guardadas", (await p.locator(".avisos").innerText()).includes("Vacaciones guardadas"));
    await Promise.all([p.waitForNavigation(), p.click("a[aria-label^='Cancelar vacaciones del 5 ene']")]);
    ok("confirma cancelar", (await p.locator("h1").innerText()) === "¿Cancelar estas vacaciones?");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Cancelar vacaciones')")]);
    ok("vacaciones canceladas", (await p.locator(".avisos").innerText()).includes("Vacaciones canceladas"));

    await p.goto(BASE + `empleados/${EMPLEADO}/corregir/?fecha=${FECHA}`);
    await p.check("input[name='checada'] >> nth=0");
    await p.check("input[name='accion'][value='AJUSTAR_HORA']");
    await p.fill("#id_hora", "06:55");
    await p.fill("#id_motivo", "Prueba de navegador");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Revisar corrección')")]);
    ok("pide confirmar la corrección", (await p.locator("#t-conf").innerText()) === "¿Guardar esta corrección?");
    await p.screenshot({ path: `${CAPTURAS}/panel-corregir-confirmar-1366-light.png`, fullPage: true, animations: "disabled" });
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Guardar corrección')")]);
    ok("corrección guardada", (await p.locator(".avisos").innerText()).includes("Corrección guardada"));
    ok("hora corregida en el historial", (await p.locator("tbody").innerText()).includes("6:55 a.m."));
    await p.close();
  }

  // Parte 5b: registro manual desde el panel del empleado, y corregirlo.
  {
    const p = await nueva({ viewport: { width: 375, height: 740 } });
    await p.goto(BASE + `manual/?empleado=${EMPLEADO}&fecha=${SIN_CHECADAS}`);
    ok("manual trae a la persona", (await p.inputValue("#id_empleado")).startsWith("Amparo Panel Ficticia ("));
    ok("manual trae el puesto", (await p.inputValue("#id_ubicacion")).startsWith("Acceso, Servicio panel"));
    await p.selectOption("#id_tipo", "SALIDA");
    await p.fill("#id_hora", "15:00");
    await p.fill("#id_motivo", "Prueba de navegador");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Revisar registro')")]);
    ok("manual sin entrada se rechaza", (await p.locator(".aviso[role='alert']").innerText()).includes("Antes falta registrar: entrada"));
    await p.selectOption("#id_tipo", "ENTRADA");
    await p.fill("#id_hora", "07:10");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Revisar registro')")]);
    ok("manual pide confirmar", (await p.locator("#t-conf").innerText()) === "¿Guardar este registro?");
    ok("manual muestra la ficha", (await p.locator("#t-persona").count()) === 1);
    const desborde = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    ok("manual confirmar sin desborde 375", desborde <= 0);
    await p.screenshot({ path: `${CAPTURAS}/panel-manual-confirmar-375-light.png`, fullPage: true, animations: "disabled" });
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Guardar registro')")]);
    ok("manual guardado", (await p.locator(".avisos").innerText()).includes("Registro manual guardado"));
    await p.goto(BASE + `empleados/${EMPLEADO}/corregir/?fecha=${SIN_CHECADAS}`);
    ok("manual se puede corregir", (await p.locator("label.opcion").first().innerText()).includes("Entrada (registro manual): 7:10 a.m."));
    await p.close();
  }

  // Parte 5c: lista de incidencias, filtro y "Marcar revisada".
  {
    const p = await nueva({ viewport: { width: 375, height: 740 } });
    await p.goto(BASE);
    const enlace = p.locator("a[href*='/panel/incidencias/?incidencia=RETARDO']").first();
    ok("inicio enlaza a incidencias", (await enlace.count()) === 1);
    await p.goto(BASE + "incidencias/?revision=pendiente&tipo=GUARDIA");
    const pendientes = async () => Number((await p.locator(".cab p").innerText()).match(/(\d+) pendiente/)[1]);
    const antes = await pendientes();
    ok("incidencias pendientes", antes >= 1 && (await p.locator("tbody tr").count()) >= 1);
    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Marcar revisada') >> nth=0")]);
    ok("pantalla de revisar", (await p.locator("h1").innerText()) === "Marcar incidencia revisada");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Marcar revisada')")]);
    ok("comentario vacío marca error", (await p.locator(".aviso[role='alert']").innerText()).includes("Escribe un comentario"));
    await p.fill("#id_comentario", "Revisado en la prueba de navegador");
    await p.screenshot({ path: `${CAPTURAS}/panel-revisar-incidencia-375-light.png`, fullPage: true, animations: "disabled" });
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Marcar revisada')")]);
    ok("incidencia revisada", (await p.locator(".avisos").innerText()).includes("Incidencia revisada"));
    ok("vuelve a la lista filtrada", p.url().includes("revision=pendiente") && p.url().includes("tipo=GUARDIA"));
    ok("queda una pendiente menos", (await pendientes()) === antes - 1);
    const desborde = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    ok("incidencias sin desborde 375", desborde <= 0);
    await p.close();
  }

  // Parte 6c: Mensajes, cuenta en el menú y en el Inicio, y "Marcar atendido".
  {
    const p = await nueva({ viewport: { width: 375, height: 740 } });
    await p.goto(BASE);
    const cuenta = async () => Number((await p.locator(".lado a[href='/panel/mensajes/'] .cuenta").textContent()).match(/\d+/)[0]);
    const antes = await cuenta();
    ok("cuenta en el menú " + antes, antes >= 2);
    const enlace = p.locator("a[href='/panel/mensajes/?estado=sin_atender']");
    ok("inicio enlaza a mensajes", (await enlace.count()) === 1 && (await enlace.innerText()).includes(String(antes)));
    await Promise.all([p.waitForNavigation(), enlace.click()]);
    ok("lista sin atender", (await p.locator("article.mensaje").count()) === antes);
    ok("teléfono para llamar", (await p.locator("article.mensaje a[href^='tel:']").count()) >= 1);
    await p.screenshot({ path: `${CAPTURAS}/panel-mensajes-sin-atender-375-light.png`, fullPage: true, animations: "disabled" });
    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Marcar atendido') >> nth=0")]);
    ok("pantalla de atender", (await p.locator("h1").innerText()) === "Marcar mensaje atendido");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Marcar atendido')")]);
    ok("comentario vacío marca error", (await p.locator(".aviso[role='alert']").innerText()).includes("qué se resolvió"));
    ok("error ligado al campo", (await p.getAttribute("#id_comentario", "aria-invalid")) === "true");
    await p.fill("#id_comentario", "Se le llamó en la prueba de navegador");
    await p.screenshot({ path: `${CAPTURAS}/panel-atender-mensaje-375-light.png`, fullPage: true, animations: "disabled" });
    // Doble clic: una sola atención.
    await Promise.all([p.waitForNavigation(), p.locator("button:has-text('Marcar atendido')").dblclick()]);
    await p.waitForLoadState();
    ok("mensaje atendido", (await p.locator(".avisos").innerText()).includes("atendido"));
    ok("vuelve a la lista filtrada", p.url().includes("estado=sin_atender"));
    ok("queda uno menos", (await cuenta()) === antes - 1 && (await p.locator("article.mensaje").count()) === antes - 1);
    await p.goto(BASE + "mensajes/?estado=atendido");
    ok("aparece atendido", (await p.locator("article.mensaje").count()) === 1 && (await p.locator("article.mensaje").innerText()).includes("Se le llamó en la prueba"));
    const desborde = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    ok("mensajes sin desborde 375", desborde <= 0);
    await p.close();
  }

  // Parte 7a: Catálogos. Agregar, error de nombre, doble envío, cambiar y desactivar.
  {
    const p = await nueva({ viewport: { width: 375, height: 740 } });
    await p.goto(BASE + "catalogos/");
    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Agregar zona')")]);
    ok("pantalla agregar zona", (await p.locator("h1").innerText()) === "Agregar zona");
    await p.fill("#id_nombre", "123");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Guardar')")]);
    ok("zona con números marca error", (await p.locator("#id_nombre-e").innerText()).includes("al menos una letra"));
    ok("error ligado al nombre", (await p.getAttribute("#id_nombre", "aria-invalid")) === "true");
    await p.fill("#id_nombre", "Zona del navegador");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Guardar')")]);
    ok("zona guardada", (await p.locator(".avisos").innerText()).includes("Guardado: Zona del navegador"));
    ok("lista filtrada en la zona nueva", /zona=\d+/.test(p.url()));
    await Promise.all([p.waitForNavigation(), p.getByRole("link", { name: "Agregar ciudad en Zona del navegador" }).click()]);
    await p.fill("#id_nombre", "Ciudad del navegador");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Guardar')")]);
    await Promise.all([p.waitForNavigation(), p.getByRole("link", { name: "Agregar servicio en Ciudad del navegador" }).click()]);
    await p.fill("#id_nombre", "Servicio del navegador");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Guardar')")]);
    await Promise.all([p.waitForNavigation(), p.getByRole("link", { name: "Agregar puesto en Servicio del navegador" }).click()]);
    ok("ruta del padre", (await p.locator(".cab p").innerText()).includes("Zona del navegador › Ciudad del navegador › Servicio del navegador"));
    await p.fill("#id_nombre", "Caseta del navegador");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Guardar')")]);
    ok("puesto sin zona horaria marca error", (await p.locator("#id_zona_horaria-e").innerText()).includes("zona horaria"));
    await p.selectOption("#id_zona_horaria", "America/Cancun");
    await p.screenshot({ path: `${CAPTURAS}/panel-catalogo-form-375-light.png`, fullPage: true, animations: "disabled" });
    // Doble clic: un solo puesto.
    await Promise.all([p.waitForNavigation(), p.locator("button:has-text('Guardar')").dblclick()]);
    await p.waitForLoadState();
    ok("puesto guardado una vez", (await p.locator("[id^='puesto-']:has-text('Caseta del navegador')").count()) === 1);
    ok("doble clic regresa al puesto", /zona=\d+/.test(p.url()) && /#puesto-\d+$/.test(p.url()));
    await p.screenshot({ path: `${CAPTURAS}/panel-catalogos-zona-375-light.png`, fullPage: true, animations: "disabled" });
    // El servicio tiene un puesto activo: no se puede desactivar.
    await Promise.all([p.waitForNavigation(), p.getByRole("link", { name: "Desactivar Servicio del navegador" }).click()]);
    ok("servicio con puesto activo no se desactiva", (await p.locator(".aviso[role='alert']").innerText()).includes("primero desactiva ese puesto")
      && (await p.locator("button:has-text('Desactivar')").isDisabled()));
    await p.goBack();
    await Promise.all([p.waitForNavigation(), p.getByRole("link", { name: "Cambiar nombre de Caseta del navegador" }).click()]);
    await p.fill("#id_nombre", "Caseta Norte del navegador");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Guardar')")]);
    ok("nombre cambiado", (await p.locator(".avisos").innerText()).includes("Caseta Norte del navegador"));
    await Promise.all([p.waitForNavigation(), p.getByRole("link", { name: "Desactivar Caseta Norte del navegador" }).click()]);
    ok("confirma los efectos", (await p.locator(".lista-efectos").innerText()).includes("0 celulares"));
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Desactivar')")]);
    ok("puesto desactivado", (await p.locator(".avisos").innerText()).includes("Desactivado") && p.url().includes("inactivos=1"));
    ok("marcado inactivo", (await p.locator("[id^='puesto-']:has-text('Caseta Norte del navegador') .inactivo").count()) === 1);
    const desborde = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    ok("catálogos sin desborde 375", desborde <= 0);
    await p.close();
  }

  // Parte 7b1: dar de alta y editar datos.
  {
    const p = await nueva({ viewport: { width: 375, height: 740 } });
    await p.goto(BASE + "empleados/");
    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Dar de alta')")]);
    await p.fill("#id_nombre_completo", "Rosaura");
    await p.selectOption("#id_tipo", "LIMPIEZA");
    await p.selectOption("#id_empresa", { index: 1 });
    await p.selectOption("#id_puesto", { index: 1 });
    await p.selectOption("#id_horario", { index: 1 });
    // Fecha del centro: el servidor no acepta cambios de puesto en fechas futuras.
    const hoy = new Date().toLocaleDateString("en-CA", { timeZone: "America/Mexico_City" });
    await p.fill("#id_fecha_alta", hoy);
    await p.fill("#id_telefono", "55123");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Dar de alta')")]);
    ok("alta: nombre sin apellidos marca error", (await p.locator("#id_nombre_completo-e").innerText()).includes("con apellidos"));
    ok("alta: teléfono corto marca error", (await p.locator("#id_telefono-e").innerText()).includes("10 dígitos"));
    ok("alta: aviso general", (await p.locator(".aviso[role='alert']").count()) === 1);
    ok("alta: conserva lo elegido", (await p.locator("#id_tipo").inputValue()) === "LIMPIEZA");
    await p.fill("#id_nombre_completo", "Rosaura Navegador Ficticia");
    await p.fill("#id_telefono", "5512345678");
    await p.screenshot({ path: `${CAPTURAS}/panel-alta-375-light.png`, fullPage: true, animations: "disabled" });
    // Doble clic: una sola alta.
    await Promise.all([p.waitForNavigation(), p.locator("button:has-text('Dar de alta')").dblclick()]);
    await p.waitForLoadState();
    ok("alta guardada", (await p.locator("h1").innerText()) === "Rosaura Navegador Ficticia");
    ok("aviso de alta", (await p.locator(".avisos").innerText()).includes("ya estaba guardada") || (await p.locator(".avisos").innerText()).includes("Alta guardada"));
    await p.goto(BASE + "empleados/?nombre=rosaura navegador");
    ok("una sola Rosaura", (await p.locator("tbody tr").count()) === 1);
    await Promise.all([p.waitForNavigation(), p.click("tbody tr a >> nth=0")]);
    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Editar datos')")]);
    ok("editar: trae los datos", (await p.locator("#id_telefono").inputValue()) === "5512345678");
    await p.fill("#id_telefono", "5598765432");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Guardar datos')")]);
    ok("datos guardados", (await p.locator(".avisos").innerText()).includes("Datos guardados"));
    ok("teléfono nuevo en la ficha", (await p.locator(".ficha").innerText()).includes("559 876 5432"));
    const desborde = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    ok("empleado sin desborde 375", desborde <= 0);
    ok("movimientos: alta y datos", (await p.locator("section[aria-labelledby='t-mov'] li").count()) === 2);
    ok("movimientos: campo en palabras", (await p.locator("section[aria-labelledby='t-mov']").innerText()).includes("Cambió: teléfono"));
    const ficha = p.url();

    // Parte 7b2: cambio de puesto, baja y deshacer baja.
    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Cambiar de puesto')")]);
    await p.selectOption("#id_puesto", { index: 2 });
    await p.fill("#id_desde", hoy);
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Cambiar de puesto')")]);
    ok("puesto: sin motivo marca error", (await p.locator("#id_motivo-e").innerText()).includes("motivo"));
    await p.fill("#id_motivo", "Rotación de prueba");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Cambiar de puesto')")]);
    ok("puesto guardado", (await p.locator(".avisos").innerText()).includes("Cambio de puesto guardado"));

    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Dar de baja')")]);
    await p.fill("#id_fecha", "2019-01-01");
    await p.fill("#id_motivo", "12");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Dar de baja')")]);
    ok("baja: fecha antes del ingreso marca error", (await p.locator("#id_fecha-e").count()) === 1);
    ok("baja: motivo con números marca error", (await p.locator("#id_motivo-e").count()) === 1);
    await p.fill("#id_fecha", hoy);
    await p.fill("#id_motivo", "Prueba del navegador");
    await p.screenshot({ path: `${CAPTURAS}/panel-baja-375-light.png`, fullPage: true, animations: "disabled" });
    await Promise.all([p.waitForNavigation(), p.locator("button:has-text('Dar de baja')").dblclick()]);
    await p.waitForLoadState();
    ok("baja guardada", (await p.locator("a:has-text('Deshacer baja')").count()) === 1);
    await p.goto(BASE);
    const cambios = await p.locator("section[aria-labelledby='t-cambios']").innerText();
    ok("cambios recientes: baja", cambios.includes("Rosaura Navegador Ficticia") && cambios.includes("Baja"));
    ok("cambios recientes: una sola baja", (await p.locator("ul.cambios li:has-text('Rosaura'):has-text('último día')").count()) === 1);
    await p.screenshot({ path: `${CAPTURAS}/panel-inicio-cambios-375-light.png`, fullPage: true, animations: "disabled" });
    await p.goto(ficha);
    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Deshacer baja')")]);
    await p.fill("#id_motivo", "Fue un error de prueba");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Deshacer baja')")]);
    ok("baja deshecha", (await p.locator(".avisos").innerText()).includes("Baja deshecha"));
    ok("vuelve a tener 'Dar de baja'", (await p.locator("a:has-text('Dar de baja')").count()) === 1);
    ok("ficha sin desborde 375 tras la 7b2", (await p.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);

    // D-155: corregir la fecha de ingreso hacia atrás, con revisión antes de guardar.
    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Corregir fecha de ingreso')")]);
    ok("ingreso: pantalla", (await p.locator("h1").innerText()) === "Corregir fecha de ingreso");
    await p.fill("#id_fecha", hoy);
    await p.fill("#id_motivo", "123");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Revisar')")]);
    ok("ingreso: misma fecha marca error", (await p.locator("#id_fecha-e").count()) === 1);
    ok("ingreso: motivo con números marca error", (await p.locator("#id_motivo-e").count()) === 1);
    const antes = new Date(Date.parse(hoy + "T12:00:00Z") - 3 * 86400000).toISOString().slice(0, 10);
    await p.fill("#id_fecha", antes);
    await p.fill("#id_motivo", "Se capturó mal en la prueba");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Revisar')")]);
    ok("ingreso: revisión dice los días", (await p.locator("form.caja").innerText()).includes("3 días"));
    ok("ingreso: revisión sin desborde 375", (await p.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);
    await p.screenshot({ path: `${CAPTURAS}/panel-ingreso-375-light.png`, fullPage: true, animations: "disabled" });
    await Promise.all([p.waitForNavigation(), p.locator("button:has-text('Guardar fecha de ingreso')").dblclick()]);
    await p.waitForLoadState();
    ok("ingreso guardado", (await p.locator(".ficha").innerText()).includes(antes.split("-").reverse().join("/")));
    ok("ingreso: un solo movimiento", (await p.locator("section[aria-labelledby='t-mov'] li:has-text('Corrección de fecha de ingreso')").count()) === 1);
    await p.close();
  }

  // Parte 7c: marcar falta desde Asistencia, doble clic, "Cambios recientes" y deshacer.
  {
    const p = await nueva({ viewport: { width: 375, height: 740 } });
    await p.goto(BASE + `asistencia/?fecha=${FECHA}&nombre=amparo`);
    ok("asistencia: qué dice el sistema", (await p.locator("td[data-t='Qué dice el sistema']").count()) === 1);
    const desdeLista = p.url();
    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Marcar falta')")]);
    ok("falta: pantalla de confirmación", (await p.locator("h1").innerText()) === "Marcar falta");
    await p.fill("#id_motivo", "123");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Marcar falta')")]);
    ok("falta: motivo con números marca error", (await p.locator("#id_motivo-e").count()) === 1);
    await p.fill("#id_motivo", "Prueba del navegador: no estaba en su puesto");
    await Promise.all([p.waitForNavigation(), p.locator("button:has-text('Marcar falta')").dblclick()]);
    await p.waitForLoadState();
    const filtros = (u) => { const x = new URL(u); x.searchParams.sort(); return x.pathname + "?" + x.searchParams; };
    ok("falta: regresa a la lista con su filtro", filtros(p.url()) === filtros(desdeLista));
    ok("falta marcada", (await p.locator(".avisos").innerText()).includes("Falta marcada"));
    ok("falta: la fila lo dice", (await p.locator("td[data-t='Qué dice el sistema']").innerText()).includes("Falta marcada por un administrador"));
    ok("falta: ofrece deshacer", (await p.locator("a:has-text('Deshacer ajuste de falta')").count()) === 1);
    ok("asistencia sin desborde 375 tras marcar", (await p.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);
    await p.screenshot({ path: `${CAPTURAS}/panel-asistencia-falta-375-light.png`, fullPage: true, animations: "disabled" });
    await p.goto(BASE);
    ok("cambios recientes: una sola falta marcada", (await p.locator("ul.cambios li:has-text('Amparo'):has-text('Falta marcada')").count()) === 1);
    await p.goto(BASE + `empleados/${EMPLEADO}/`);
    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Deshacer ajuste de falta')")]);
    await p.fill("#id_motivo", "Fue un error de prueba");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Deshacer ajuste de falta')")]);
    ok("ajuste deshecho", (await p.locator(".avisos").innerText()).includes("Ajuste deshecho"));
    ok("vuelve a ofrecer marcar", (await p.locator("a:has-text('Marcar falta')").count()) >= 1);
    await p.close();
  }

  // Horarios (D-124): crear uno, error junto a su campo, doble clic y asignarlo a
  // quien no tiene horario desde Asistencia.
  {
    const p = await nueva({ viewport: { width: 375, height: 740 } });
    await p.goto(BASE + "horarios/");
    ok("horarios: en el menú", (await p.locator(".lado a[href='/panel/horarios/']").count()) === 1);
    const sinHorario = async () => { const t = await p.locator(".aviso:has-text('horario hoy')").allInnerTexts(); return t.length ? parseInt(t[0], 10) : 0; };
    const antesSin = await sinHorario();
    ok("horarios: avisa quién no tiene", antesSin >= 1);
    await Promise.all([p.waitForNavigation(), p.click(".cab a:has-text('Agregar horario')")]);
    await p.fill("#id_nombre", "Vespertino del navegador");
    await p.fill("#id_entrada", "15:00");
    await p.fill("#id_salida", "07:00");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Guardar')")]);
    ok("horario: salida antes de la entrada marca error", (await p.locator("#id_salida-e").count()) === 1);
    await p.fill("#id_entrada", "14:00");
    await p.fill("#id_salida", "22:00");
    await Promise.all([p.waitForNavigation(), p.locator("button:has-text('Guardar')").dblclick()]);
    await p.waitForLoadState();
    ok("horario guardado", (await p.locator(".avisos").innerText()).includes("Horario"));
    ok("horario: uno solo tras doble clic", (await p.locator("td[data-t='Nombre']:has-text('Vespertino del navegador')").count()) === 1);
    ok("horarios sin desborde 375", (await p.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);
    await p.screenshot({ path: `${CAPTURAS}/panel-horarios-375-light.png`, fullPage: true, animations: "disabled" });
    await p.goto(BASE + "asistencia/?estado=ERROR");
    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Asignar horario')")]);
    ok("asignar horario: pantalla", (await p.locator("h1").innerText()) === "Asignar horario");
    await p.selectOption("#id_horario", { label: "Vespertino del navegador: 2:00 p.m. a 10:00 p.m." });
    await p.fill("#id_motivo", "Prueba del navegador: le faltaba horario");
    await Promise.all([p.waitForNavigation(), p.locator("button:has-text('Guardar horario')").dblclick()]);
    await p.waitForLoadState();
    ok("horario asignado", (await p.locator(".avisos").innerText()).includes("Horario guardado desde"));
    ok("ficha: ahora dice cambiar horario", (await p.locator(".cab a:has-text('Cambiar horario')").count()) === 1);
    await p.goto(BASE);
    ok("cambios recientes: un cambio de horario", (await p.locator("ul.cambios li:has-text('Cambio de horario')").count()) === 1);
    await p.goto(BASE + "horarios/");
    ok("horarios: una persona menos sin horario", (await sinHorario()) === antesSin - 1);
    await p.close();
  }

  // Celulares (D-127): código desde el panel, activar un celular, suspenderlo
  // (el celular muestra el aviso fijo) y reactivarlo.
  {
    const p = await nueva({ viewport: { width: 1366, height: 850 } });
    await p.goto(BASE + "celulares/");
    ok("celulares: en el menú", (await p.locator(".lado a[href='/panel/celulares/']").count()) === 1);
    ok("celulares: lista", (await p.locator("td[data-t='Celular']:has-text('Celular del panel')").count()) === 1);
    await Promise.all([p.waitForNavigation(), p.click(".cab a:has-text('Generar código de activación')")]);
    const valor = await p.locator("#id_puesto option").evaluateAll((os) => (os.find((o) => / Acceso$/.test(o.textContent)) || {}).value);
    await p.selectOption("#id_puesto", valor);
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Generar código')")]);
    const codigo = (await p.locator(".codigo strong").allInnerTexts()).join("");
    ok("código: dos grupos de cuatro", /^[2-9A-HJ-NP-Z]{8}$/.test(codigo));
    await p.screenshot({ path: `${CAPTURAS}/panel-celular-codigo-generado-1366-light.png`, fullPage: true, animations: "disabled" });

    const tel = await (await navegador.newContext({ viewport: { width: 375, height: 740 } })).newPage();
    await tel.goto("http://localhost:8001/celular/activar/");
    await tel.fill("#id_codigo", codigo);
    await Promise.all([tel.waitForNavigation(), tel.click("button")]);
    ok("celular activado con el código del panel", tel.url().endsWith("/celular/"));
    // Sin señal (página "Sin conexión" del trabajador) mientras lo suspenden.
    await tel.evaluate(() => navigator.serviceWorker.ready);
    await tel.reload();
    await tel.context().setOffline(true);
    await tel.reload();
    ok("celular sin señal antes de suspender", (await tel.innerText("main")).includes("No se puede registrar en este momento"));

    await p.goto(BASE + "celulares/?estado=activos");
    const fila = p.locator("tr", { has: p.locator("td[data-t='Puesto']:has-text('Acceso')") }).filter({ hasText: "Ninguna" }).filter({ hasNotText: "Celular del panel" });
    ok("celulares: aparece el nuevo", (await fila.count()) === 1);
    await Promise.all([p.waitForNavigation(), fila.locator("a:has-text('Suspender')").click()]);
    ok("suspender: avisa del otro celular", (await p.locator("li:has-text('1 celular activo más')").count()) === 1);
    await p.fill("#id_motivo", "Prueba del navegador: se queda en la oficina");
    await Promise.all([p.waitForNavigation(), p.locator("button:has-text('Suspender')").dblclick()]);
    await p.waitForLoadState();
    ok("celular suspendido", (await p.locator(".avisos").innerText()).includes("Celular suspendido"));
    ok("suspender: regresa a la lista filtrada", p.url().endsWith("/panel/celulares/?estado=activos"));

    await tel.context().setOffline(false);
    await llega("sin conexión pasa sola al aviso de suspendido", tel.waitForSelector("h1:has-text('Este celular está suspendido')", { timeout: 25000 }));
    await tel.reload();
    ok("celular: aviso de suspendido", (await tel.locator("h1").innerText()) === "Este celular está suspendido");
    ok("celular: sin botones", (await tel.locator("button").count()) === 0);
    ok("celular suspendido sin desborde", (await tel.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);
    await tel.screenshot({ path: `${CAPTURAS}/celular-suspendido-375.png`, fullPage: true });

    await p.goto(BASE + "celulares/?estado=suspendidos");
    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Reactivar')")]);
    await p.fill("#id_motivo", "Prueba del navegador: ya regresó");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Reactivar')")]);
    ok("celular reactivado", (await p.locator(".avisos").innerText()).includes("Celular reactivado"));
    await tel.reload();
    ok("celular: vuelve a funcionar sin código", (await tel.locator("h1").count()) === 0 || !(await tel.locator("h1").innerText()).includes("suspendido"));
    await tel.context().close();
    await p.close();
  }

  // Reglas (D-130): cambiar una regla, error junto a su campo, confirmar con
  // resumen, doble clic y la versión nueva en el historial.
  {
    const p = await nueva({ viewport: { width: 375, height: 740 } });
    await p.goto(BASE + "reglas/");
    ok("reglas: en el menú", (await p.locator(".lado a[href='/panel/reglas/']").count()) === 1);
    const versionesAntes = await p.locator("details.version").count();
    await Promise.all([p.waitForNavigation(), p.click(".cab a:has-text('Cambiar reglas')")]);
    // Otro valor que el actual, para no depender de lo que ya haya en la base.
    const tol = (Number(await p.inputValue("#id_tolerancia_entrada_min")) % 100) + 1;
    const desde = await p.inputValue("#id_vigente_desde");
    await p.fill("#id_tolerancia_entrada_min", "200");
    await p.fill("#id_motivo", "Prueba del navegador: tolerancia nueva");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Revisar cambios')")]);
    ok("reglas: fuera de rango marca el campo", (await p.locator("#id_tolerancia_entrada_min-e").count()) === 1);
    await p.fill("#id_tolerancia_entrada_min", String(tol));
    // Un festivo dos días después de la fecha mínima que propone el formulario.
    const manana = new Date(Date.parse(desde + "T12:00:00Z") + 2 * 86400000).toISOString().slice(0, 10);
    await p.fill("#id_festivo_1", manana);
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Revisar cambios')")]);
    ok("reglas: confirmación", (await p.locator("h1").innerText()) === "¿Guardar estas reglas?");
    ok("reglas: resumen antes y después", (await p.locator("td[data-t='Después']").allInnerTexts()).some((t) => t.includes(`${tol} minuto`)));
    ok("reglas confirmar sin desborde 375", (await p.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);
    await p.screenshot({ path: `${CAPTURAS}/panel-reglas-confirmar-375-light.png`, fullPage: true, animations: "disabled" });
    await Promise.all([p.waitForNavigation(), p.locator("button:has-text('Guardar reglas')").dblclick()]);
    await p.waitForLoadState();
    ok("reglas guardadas", (await p.locator(".avisos").innerText()).includes("Reglas guardadas"));
    ok("reglas: una sola versión nueva", (await p.locator("details.version").count()) === Math.min(versionesAntes + 1, 50));
    ok("reglas: la nueva en el historial", (await p.locator("details.version").first().innerText()).includes(`${tol} minuto`));
    await p.close();
  }

  // Bitácora (D-132): lo hecho arriba aparece en español, con filtro por tipo.
  {
    const p = await nueva({ viewport: { width: 375, height: 740 } });
    await p.goto(BASE + "bitacora/?tipo=reglas");
    ok("bitácora: en el menú", (await p.locator(".lado a[href='/panel/bitacora/']").count()) === 1);
    ok("bitácora: reglas guardadas", (await p.locator("td[data-t='Qué hizo']").first().innerText()).includes("Guardó reglas nuevas"));
    ok("bitácora: enlace a reglas", (await p.locator("td[data-t='Qué hizo'] a[href='/panel/reglas/']").count()) >= 1);
    ok("bitácora sin desborde 375", (await p.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);
    await p.goto(BASE + "bitacora/");
    ok("bitácora: también lo de celulares", (await p.locator("td[data-t='Tipo']").allInnerTexts()).includes("Celulares"));
    await p.screenshot({ path: `${CAPTURAS}/panel-bitacora-375-light.png`, fullPage: true, animations: "disabled" });
    await p.close();
  }

  // Administradores (D-132): no a uno mismo; un código incorrecto no desactiva
  // ni se vuelve a mostrar.
  {
    const p = await nueva({ viewport: { width: 1366, height: 900 } });
    await p.goto(BASE + "administradores/");
    ok("administradores: en el menú", (await p.locator(".lado a[href='/panel/administradores/']").count()) === 1);
    ok("administradores: sin desactivarse a sí mismo", (await p.locator("tr:has-text('(tú)') a:has-text('Desactivar')").count()) === 0);
    await p.screenshot({ path: `${CAPTURAS}/panel-administradores-1366-light.png`, fullPage: true, animations: "disabled" });
    await Promise.all([p.waitForNavigation(), p.click("tr:has-text('supervisora_panel') a:has-text('Desactivar')")]);
    await p.fill("#id_motivo", "Prueba del navegador: código incorrecto");
    await p.fill("#id_codigo", "000000");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Desactivar cuenta')")]);
    ok("administradores: código incorrecto marcado", (await p.locator("#id_codigo-e").count()) === 1);
    ok("administradores: el código no se vuelve a mostrar", (await p.inputValue("#id_codigo")) === "");
    ok("administradores: el motivo se conserva", (await p.inputValue("#id_motivo")).includes("código incorrecto"));
    await p.goto(BASE + "administradores/");
    ok("administradores: sigue activa", (await p.locator("tr:has-text('supervisora_panel') td[data-t='Estado']").innerText()).startsWith("Activa"));
    await p.close();
  }

  // Reportes (9a): elegir empresa, lugar y periodo y ver la vista previa.
  for (const [ancho, alto] of [[375, 740], [1366, 850]]) {
    const p = await nueva({ viewport: { width: ancho, height: alto } });
    await p.goto(BASE + "reportes/");
    ok(`reportes ${ancho}: en el menú`, (await p.locator(".lado a[href='/panel/reportes/']").count()) === 1);
    await p.selectOption("#r-empresa", { label: "Empresa del panel" });
    const lugar = await p.locator("#r-lugar optgroup[label='Servicios'] option", { hasText: "Servicio panel" }).first().getAttribute("value");
    await p.selectOption("#r-lugar", lugar);
    // La semana de hace 7 días ya cerró completa y tiene checadas sembradas.
    await p.selectOption("#r-periodo", "SEMANAL");
    await p.fill("#r-fecha", new Date(Date.parse(FECHA + "T12:00:00Z") - 7 * 86400000).toISOString().slice(0, 10));
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Ver reporte')")]);
    ok(`reportes ${ancho}: título`, (await p.locator("#t-reporte").innerText()).startsWith("Reporte de asistencia semanal"));
    ok(`reportes ${ancho}: la persona`, (await p.locator(".persona-reporte h3", { hasText: "Amparo Panel Ficticia" }).count()) === 1);
    ok(`reportes ${ancho}: días con casilla`, (await p.locator("td[data-t='Incidencias']").count()) > 0);
    ok(`reportes ${ancho}: la elección se conserva`, (await p.inputValue("#r-periodo")) === "SEMANAL" && (await p.inputValue("#r-lugar")) === lugar);
    ok(`reportes ${ancho}: sin desborde`, (await p.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);
    await p.screenshot({ path: `${CAPTURAS}/panel-reporte-semanal-${ancho}-light.png`, fullPage: ancho !== 375, animations: "disabled" });
    // Anual (D-138): información general de los 12 meses.
    await p.selectOption("#r-periodo", "ANUAL");
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Ver reporte')")]);
    ok(`reportes ${ancho}: anual con 12 meses`, (await p.locator("[aria-label='Información general por mes'] tbody tr").count()) === 13);
    ok(`reportes ${ancho}: anual sin desborde`, (await p.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);
    await p.screenshot({ path: `${CAPTURAS}/panel-reporte-anual-${ancho}-light.png`, fullPage: true, animations: "disabled" });
    await p.close();
  }

  // Verificación antes de exportar (9b): anomalías por persona, 60 s del servidor,
  // recorrido hasta el final y la pregunta final.
  for (const [ancho, alto] of [[375, 740], [1366, 850]]) {
    const p = await nueva({ viewport: { width: ancho, height: alto } });
    await p.goto(BASE + "reportes/");
    await p.selectOption("#r-empresa", { label: "Empresa del panel" });
    const lugar = await p.locator("#r-lugar optgroup[label='Servicios'] option", { hasText: "Servicio panel" }).first().getAttribute("value");
    await p.selectOption("#r-lugar", lugar);
    await p.selectOption("#r-periodo", "SEMANAL");
    await p.fill("#r-fecha", new Date(Date.parse(FECHA + "T12:00:00Z") - 7 * 86400000).toISOString().slice(0, 10));
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Ver reporte')")]);
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Verificar para exportar')")]);
    const id = `verificación ${ancho}`;
    ok(`${id}: título`, (await p.locator("h1").innerText()) === "Verificar el reporte antes de exportar");
    ok(`${id}: exportar apagado`, await p.locator("#boton-exportar").isDisabled());
    ok(`${id}: dice qué falta`, (await p.locator("#faltantes li").count()) >= 2);
    ok(`${id}: sin desborde`, (await p.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);
    const antes = await p.locator("#texto-tiempo").textContent();
    await llega(`${id}: cuenta regresiva`, p.waitForFunction((t) => document.getElementById("texto-tiempo").textContent !== t, antes, { timeout: 5000 }));
    await p.screenshot({ path: `${CAPTURAS}/panel-verificacion-${ancho}-light.png`, animations: "disabled" });
    ok(`${id}: el recorrido no se marca solo al cargar`, await p.locator("#form-final").isVisible() || (await p.locator("#form-final").count()) === 1 && !(await p.locator("#texto-final").innerText()).startsWith("llegaste"));
    if (ancho === 375) {
      // Llegar directo al final (enlace con #exportar) tampoco cuenta como recorrido.
      let avisos = 0;
      p.on("request", (q) => { if (q.method() === "POST") avisos += 1; });
      await p.goto(p.url().split("#")[0] + "#exportar");
      // Tres cuadros de dibujo: los IntersectionObserver ya entregaron su primera observación
      // y, si hubieran dado el recorrido por hecho, ya habrían enviado el aviso al servidor.
      await p.evaluate(() => new Promise((f) => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(f)))));
      ok(`${id}: saltar al final no cuenta`, avisos === 0 && !(await p.locator("#texto-final").innerText()).startsWith("llegaste"));
      await p.close();
      continue;
    }
    // Revisada, sin recargar la página.
    const personas = await p.locator("form.marcar").count();
    ok(`${id}: hay anomalías sembradas`, personas > 0);
    const url = p.url();
    for (let i = 0; i < personas; i += 1) {
      await p.locator("form.marcar button").first().click();
      await p.waitForFunction((n) => document.querySelectorAll("form.marcar").length === n, personas - i - 1);
    }
    ok(`${id}: sin recargar`, p.url() === url);
    ok(`${id}: todas revisadas`, (await p.locator("#texto-anomalias").innerText()) === "todas revisadas.");
    // Llegar al final lo avisa solo.
    await p.locator("#exportar").scrollIntoViewIfNeeded();
    await p.waitForSelector("#form-final", { state: "hidden" });
    ok(`${id}: llegó al final`, (await p.locator("#texto-final").innerText()).startsWith("llegaste"));
    ok(`${id}: todavía apagado por el tiempo`, await p.locator("#boton-exportar").isDisabled());
    // El tiempo lo cuenta el servidor: hay que esperarlo de verdad.
    await p.waitForFunction(() => !document.getElementById("boton-exportar").disabled, null, { timeout: 70000 });
    ok(`${id}: anuncio`, (await p.locator("#anuncio").innerText()).includes("ya puedes exportar"));
    await Promise.all([p.waitForNavigation(), p.click("#boton-exportar")]);
    ok(`${id}: pregunta final`, (await p.locator("h1").innerText()) === "¿Está seguro de que el formato es correcto?");
    await p.screenshot({ path: `${CAPTURAS}/panel-verificacion-confirmar-${ancho}-light.png`, animations: "disabled" });
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Sí, el formato es correcto')")]);
    ok(`${id}: verificado`, (await p.locator("h1").innerText()) === "Reporte verificado");
    await p.goto(BASE + "bitacora/?tipo=reportes");
    ok(`${id}: en la bitácora`, (await p.locator("text=Verificó el reporte").count()) === 1);
    await p.close();
  }

  // Modo elegido: se aplica, se recuerda y gana sobre el del equipo.
  {
    const p = await nueva({ viewport: { width: 1366, height: 850 }, colorScheme: "light" });
    await p.goto(BASE);
    ok("empieza en claro", CLARO(await p.evaluate(TONO)));
    await p.selectOption("#modo", "oscuro");
    await p.waitForFunction(QUIETA); // el fondo cambia con una transición
    ok("cambia a oscuro", OSCURO(await p.evaluate(TONO)));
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
    // Con Reportes (9a) ya no queda ninguna sección "Próximamente".
    ok("sin secciones pendientes", (await p.locator(".pronto").count()) === 0);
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
    await llega("Esc cierra", p.locator(".lado a").first().waitFor({ state: "hidden", timeout: 2000 }));
    ok("foco regresa", (await p.evaluate(() => document.activeElement.id)) === "abrir");
    ok("contenido activo al cerrar", !(await p.evaluate(() => document.querySelector(".columna").inert)));
    await p.click("#abrir");
    await p.click("#velo", { position: { x: 360, y: 400 } });
    ok("velo cierra", !(await p.locator(".lado a").first().isVisible()));
    await p.close();
  }

  // Admin con la CSP estricta: carga sus estilos y scripts sin bloqueos.
  {
    const p = await nueva({ viewport: { width: 1366, height: 850 } });
    for (const ruta of ["", "segundo-factor/respaldo/", "password_change/"]) {
      const r = await p.goto(`http://localhost:8001/administracion/${ruta}`);
      const fondo = await p.evaluate(() => getComputedStyle(document.querySelector("#header")).backgroundColor);
      ok(`admin ${ruta || "inicio"}: carga con estilos`, r.status() === 200 && fondo !== "rgba(0, 0, 0, 0)");
      ok(`admin ${ruta || "inicio"}: CSP estricta`, (r.headers()["content-security-policy"] || "").startsWith("default-src 'none'; script-src 'self'"));
    }
    await p.close();
    // Entrar: doble clic en el botón envía una sola vez.
    const ctx = await navegador.newContext({ viewport: { width: 375, height: 740 } });
    const q = await ctx.newPage();
    q.on("console", (m) => { if (m.type() === "error" || /Content Security Policy/i.test(m.text())) errores.push(m.text()); });
    q.on("pageerror", (e) => errores.push(e.message));
    let envios = 0;
    q.on("request", (req) => { if (req.method() === "POST") envios += 1; });
    await q.goto("http://localhost:8001/administracion/login/");
    await q.fill("#id_username", "nadie_ficticio");
    await q.fill("#id_password", "contrasena-incorrecta-ficticia");
    await Promise.all([
      q.waitForNavigation(),
      q.dblclick("input[type=submit]"),
    ]);
    ok("admin: doble clic envía una vez", envios === 1);
    await ctx.close();
  }

  // Importar empleados desde Excel (P-022): plantilla, archivo con errores, archivo bien
  // y doble clic en Registrar.
  {
    const p = await nueva({ viewport: { width: 375, height: 740 } });
    await p.goto(BASE + "empleados/");
    await Promise.all([p.waitForNavigation(), p.click("a:has-text('Importar desde Excel')")]);
    ok("importar: abre", (await p.locator("h1").innerText()) === "Importar empleados desde Excel");
    const [bajada] = await Promise.all([p.waitForEvent("download"), p.click("a:has-text('Descargar plantilla')")]);
    ok("importar: plantilla", bajada.suggestedFilename() === "plantilla-empleados.xlsx");
    await p.setInputFiles("#archivo", process.env.EXCEL_MAL);
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Revisar archivo')")]);
    const conErrores = await p.locator("main").innerText();
    ok("importar: avisa errores por fila", conErrores.includes("2 de 2 filas tienen algo que corregir")
      && conErrores.includes("10 dígitos") && conErrores.includes("con apellidos"));
    ok("importar: con errores no deja registrar", (await p.locator("button:has-text('Registrar')").count()) === 0);
    ok("importar: errores sin desborde", (await p.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);
    await p.screenshot({ path: `${CAPTURAS}/panel-importar-errores-375.png`, fullPage: true, animations: "disabled" });
    await p.setInputFiles("#archivo", process.env.EXCEL_BIEN);
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Revisar archivo')")]);
    const bien = await p.locator("main").innerText();
    ok("importar: análisis limpio", bien.includes("Todo está bien") && bien.includes("Caseta Poniente")
      && bien.includes("08:00 a 16:00"));
    ok("importar: análisis sin desborde", (await p.evaluate(() => document.documentElement.scrollWidth - innerWidth)) <= 0);
    await p.screenshot({ path: `${CAPTURAS}/panel-importar-analisis-375.png`, fullPage: true, animations: "disabled" });
    await Promise.all([p.waitForNavigation(), p.dblclick("button:has-text('Registrar 2 personas')")]);
    await p.waitForLoadState("networkidle");
    const tras = await p.locator("main").innerText();
    ok("importar: registró", /Se registraron 2 personas|ya estaba guardada/.test(tras));
    await p.goto(BASE + "empleados/?nombre=importad");
    ok("importar: doble clic registra una vez", (await p.locator("tbody tr").count()) === 2);
    await p.close();
  }

  // Salir: cierra la sesión; el panel ya no se muestra y no revela la ruta del admin.
  {
    const p = await nueva({ viewport: { width: 1366, height: 850 } });
    await p.goto(BASE);
    await Promise.all([p.waitForNavigation(), p.click("button:has-text('Salir')")]);
    // Se espera un 404 y la página 404 de desarrollo (DEBUG) trae estilos incrustados que la
    // CSP bloquea: solo esos dos avisos, y solo en esta página, se apartan. Cualquier otro cuenta.
    const avisos404 = [
      /^Failed to load resource: the server responded with a status of 404 \(Not Found\)$/,
      /^Applying inline style violates the following Content Security Policy directive 'style-src 'self''\./,
    ];
    p.esperado = (t) => p.url() === BASE && avisos404.some((x) => x.test(t));
    const r = await p.goto(BASE);
    p.esperado = null;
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
