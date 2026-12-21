# Guía del sistema de asistencia A&B

> Borrador en construcción (P-023). Cada operación nueva agrega aquí su sección antes de programarse; las que ya existían se escriben al final del proyecto. Nada es oficial hasta que lo apruebe el jefe de la empresa.

Cada sección sigue el mismo orden:

1. **Para qué sirve**: el problema que resuelve.
2. **Cómo se hace**: los pasos en el panel.
3. **Lógica del sistema**: qué revisa y qué guarda, en palabras.
4. **Qué no permite y por qué**.
5. **Qué queda registrado**.

## Índice

1. [Captura del panel completo](#1-captura-del-panel-completo)
   - 1.1 [Elegir la empresa](#11-elegir-la-empresa)
2. Inicio y Resúmenes *(por escribir)*
3. Empleados
   - 3.1 Dar de alta *(por escribir)*
   - 3.2 Importar desde Excel *(por escribir)*
   - 3.3 Editar datos *(por escribir)*
   - 3.4 [Corregir la fecha de ingreso](#34-corregir-la-fecha-de-ingreso)
   - 3.5 Cambiar de puesto *(por escribir)*
   - 3.6 Cambiar horario *(por escribir)*
   - 3.7 Dar de baja y deshacer la baja *(por escribir)*
4. Asistencia: registro manual, corregir checadas, marcar y quitar faltas, vacaciones *(por escribir)*
5. Incidencias y Mensajes *(por escribir)*
6. Reportes: vista previa, verificación, exportar y contraseña del mes *(por escribir)*
7. Configuración: Horarios, Catálogos, Celulares, Reglas *(por escribir)*
8. Bitácora y Administradores *(por escribir)*
9. El celular del puesto (pantallas del empleado) *(por escribir)*

## 1. Captura del panel completo

*(Se toma al final, con el diseño visual terminado: D-142.)*

---

## 1.1 Elegir la empresa

### Para qué sirve

El sistema atiende a tres empresas (A&B, Shalom y Zabdi) y cada persona pertenece a una. El selector de empresa permite trabajar con una sola a la vez, o con las tres juntas, sin repetir el filtro en cada pantalla.

### Cómo se hace

1. En la barra de arriba de cualquier pantalla del panel, en "Empresa", elige una de las tres o "Todas las empresas".
2. Oprime "Cambiar". La pantalla se vuelve a abrir ya con esa empresa.
3. El nombre de la empresa elegida aparece también en la barra lateral, bajo "Asistencia A&B".

### Lógica del sistema

- La elección se guarda en la sesión del administrador: se conserva al cambiar de sección y termina al salir. Cada administrador tiene la suya; no afecta a los demás.
- Al entrar al panel, la elección es "Todas las empresas".
- Con una empresa elegida, se filtran: Inicio (personal del momento, atención inmediata, cambios recientes, gráficas, mensajes sin atender), Resúmenes, Empleados, Asistencia, Incidencias y Mensajes. El número de mensajes sin atender del menú también es el de esa empresa.
- En Reportes, la empresa elegida viene seleccionada; se puede cambiar ahí, porque cada reporte es de una sola empresa.
- No se filtran Catálogos, Horarios, Celulares y Reglas, porque los lugares, horarios y celulares son compartidos por las tres empresas (D-078), ni Bitácora y Administradores.
- Registro manual y la ficha de cada persona no se filtran: se llega a la persona por su nombre o desde una lista ya filtrada.
- El filtro "Empresa" que tenían por separado Empleados, Asistencia, Incidencias, Mensajes y Resúmenes desaparece: el selector de arriba lo sustituye.

### Qué no permite y por qué

- Solo se puede elegir una empresa activa. Si una empresa se desactiva mientras está elegida, el panel vuelve a "Todas las empresas".
- Un valor alterado (un número que no existe, letras, una empresa inactiva) no se guarda y se avisa: "Esa empresa no se puede elegir".
- Después de cambiar, el panel regresa a la misma pantalla del panel; nunca a una dirección de otro sitio.
- El cambio solo se hace con el botón (con la protección contra envíos desde otros sitios); abrir una dirección no cambia la empresa.

### Qué queda registrado

Nada en la bitácora: elegir empresa es una forma de ver, no cambia datos (igual que un filtro).

---

## 3.4 Corregir la fecha de ingreso

### Para qué sirve

La **fecha de ingreso** es el primer día en que el sistema espera que la persona trabaje. Desde ese día revisa cada jornada: si checó, si llegó tarde, si faltó. Antes de ese día no le cuenta nada.

Esta operación corrige una fecha de ingreso **mal capturada** en el alta. Ejemplo: Rosa entró el 3 de noviembre y quedó registrada el 10.

Es para casos específicos. En la operación normal, el día que el sistema empieza a usarse se da de alta a todo el personal de las tres empresas con esa fecha de ingreso, y desde ahí el sistema empieza a contar sus registros. Si después hace falta corregir la fecha de alguien, se usa esta operación.

No sirve para un reingreso: si alguien se fue y regresa, eso es una baja y un alta nueva.

### Cómo se hace

1. Empleados, abrir la ficha de la persona, botón **"Corregir fecha de ingreso"**.
2. Escribir la fecha correcta y el motivo (obligatorio, con palabras; por ejemplo "Se capturó mal en el alta, entró el lunes 3").
3. **"Revisar"**: el sistema muestra qué va a pasar (cuántos días se agregan o se quitan del cálculo y qué puesto y horario tendrán).
4. **"Guardar fecha de ingreso"** para confirmar, o "Volver" para cambiar algo.

### Lógica del sistema

**Si la fecha se mueve hacia atrás** (del 10 al 3 de noviembre):

- Los días del 3 al 9 empiezan a contar. Para calcular cada día el sistema necesita saber en qué puesto estaba (por su zona horaria) y qué horario tenía (a qué hora debía llegar).
- El sistema **extiende hacia atrás el puesto y el horario con los que entró**: agrega al historial "desde el 3: el mismo puesto y el mismo horario que tenía el 10". No edita lo anterior; solo agrega.
- Los días que debía trabajar y **no tienen checadas** cuentan como **"Asistencia por corrección de ingreso"**: asistencia completa según su horario, con su hora de comida normal, sin retardo ni otras incidencias. No se inventan checadas (tienen valor legal): el día dice de dónde sale la asistencia. Lo único que queda registrado es la corrección de la fecha de ingreso (D-157).
- Los días que **sí tienen checadas** se calculan con ellas, como cualquier día.
- Los días de descanso siguen siendo descanso.
- En el reporte, esos días dicen "Según horario" en entrada, comida y salida, y en observaciones: "Asistencia por corrección de la fecha de ingreso, sin checadas".
- Si después un administrador marca falta en uno de esos días, vale la falta marcada.
- Antes de guardar, la pantalla avisa cuántos días se agregan y en cuántos hay checadas.
- Si la persona no tenía horario al ingresar, los días agregados también quedan sin horario ("sin calcular") y la pantalla lo dice.
- Checadas que ya existían en esos días (antes marcadas como "fuera de su periodo") pasan a contar normalmente.
- Las reglas de negocio (tolerancia, días laborales) valen desde una fecha. Si la fecha nueva queda antes de las primeras reglas registradas (hoy, el 1 de enero de 2026), esos días salen "sin calcular" hasta que haya reglas para ellos.

**Si la fecha se mueve hacia adelante** (del 3 al 10 de noviembre):

- Los días del 3 al 9 dejan de contar: ya no salen ni como asistencia ni como falta.
- Solo se permite si en esos días **no hay registros** de la persona (ver abajo). El puesto y el horario siguen siendo los de su historial.

**En los dos casos**, los reportes ya verificados que incluían esos días piden verificarse otra vez, porque su contenido cambió (la verificación se ata al contenido).

### Qué no permite y por qué

- **Moverla hacia adelante si hay checadas o registros manuales antes de la fecha nueva.** Si de verdad entró después, esas checadas son un error o de otra persona; las checadas tienen valor legal y nunca se borran. Primero se aclara qué pasó y, si corresponde, se anulan desde "Corregir checada" (queda auditado). El aviso dice la fecha del primer registro.
- **Moverla hacia adelante si hay vacaciones, faltas marcadas o quitadas, o cambios de puesto u horario antes de la fecha nueva.** Son decisiones que suponen que ya trabajaba; primero se cancelan o deshacen.
- **Una fecha después de su baja**, antes de su fecha de nacimiento, anterior a 2020 o más de 60 días adelante (la misma regla del alta).
- **La misma fecha que ya tiene.**
- **Guardar si otro administrador cambió la fecha mientras se revisaba.** El sistema avisa la fecha actual y pide revisar de nuevo.

### Qué queda registrado

- En el **historial de la persona** (su ficha y "Cambios recientes" del Inicio): "Corrección de fecha de ingreso", la fecha nueva y la anterior, el motivo, quién y cuándo. De ese registro sale qué días cuentan como "Asistencia por corrección de ingreso".
- En la **Bitácora**: quién corrigió la fecha de ingreso de quién, con la fecha anterior y la nueva (sin el motivo, que puede traer datos personales).
- Si se movió hacia atrás, las asignaciones de puesto y horario agregadas, con su autor.
- Un doble clic en "Guardar" guarda una sola corrección.
