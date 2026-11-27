/* Utilidades compartidas: API JSON, sesión, toasts, modales, filtros y formato. */

const $ = (sel, raiz = document) => raiz.querySelector(sel);
const $$ = (sel, raiz = document) => [...raiz.querySelectorAll(sel)];

function esc(valor) {
  if (valor === null || valor === undefined) return "";
  return String(valor).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function api(ruta, opciones = {}) {
  const url = ruta.startsWith("/api/") ? ruta : `/api/v1${ruta}`;
  const init = { credentials: "same-origin", ...opciones };
  if (init.body && typeof init.body !== "string") {
    init.body = JSON.stringify(init.body);
    init.headers = { "Content-Type": "application/json", ...(opciones.headers || {}) };
  }
  const resp = await fetch(url, init);
  if (resp.status === 401) {
    location.href = "/login";
    const err = new Error("Sesión expirada");
    err.codigo = "NO_AUTENTICADO";
    throw err;
  }
  let datos = null;
  try { datos = await resp.json(); } catch (_) { /* sin cuerpo */ }
  if (!resp.ok) {
    const err = new Error(datos?.mensaje || `Error HTTP ${resp.status}`);
    err.codigo = datos?.codigo || `HTTP_${resp.status}`;
    err.detalle = datos?.detalle || [];
    err.status = resp.status;
    throw err;
  }
  return datos;
}

/* ---------- toast ---------- */
function notificar(mensaje, tipo = "info", codigo = "") {
  const t = $("#toast");
  if (!t) return;
  t.className = `visible ${tipo}`;
  t.innerHTML = `${codigo ? `<span class="codigo">${esc(codigo)}</span>` : ""}${esc(mensaje)}`;
  clearTimeout(t._reloj);
  t._reloj = setTimeout(() => { t.className = ""; }, 5200);
}

function notificarError(err) {
  const detalle = Array.isArray(err.detalle) && err.detalle.length ? ` — ${err.detalle[0]}` : "";
  notificar(`${err.mensaje || err.message}${detalle}`, "error", err.codigo || "");
}

/* ---------- sesión ---------- */
async function cerrarSesion() {
  try { await api("/auth/logout", { method: "POST" }); } finally { location.href = "/login"; }
}

/* ---------- modales ---------- */
function abrirDialogo(id) { const d = document.getElementById(id); if (d) d.showModal(); }
function cerrarDialogo(id) { const d = document.getElementById(id); if (d) d.close(); }

function confirmarAccion({ titulo, texto, campoMotivo = false, confirmarTexto = "Confirmar" }) {
  return new Promise((resolver) => {
    const dlg = document.createElement("dialog");
    dlg.innerHTML = `
      <h2>${esc(titulo)}</h2>
      <p class="tenue pequeno">${esc(texto)}</p>
      ${campoMotivo ? `<label for="motivo-dlg">Motivo <span class="req">*</span></label>
        <input id="motivo-dlg" type="text" maxlength="300" style="width:100%" required>` : ""}
      <div class="dialogo-acciones">
        <button class="btn" value="cancelar">Cancelar</button>
        <button class="btn btn-peligro" value="ok">${esc(confirmarTexto)}</button>
      </div>`;
    document.body.appendChild(dlg);
    dlg.addEventListener("close", () => {
      const motivo = dlg.querySelector("#motivo-dlg")?.value?.trim() || null;
      const ok = dlg.returnValue === "ok";
      dlg.remove();
      if (ok && campoMotivo && (!motivo || motivo.length < 3)) {
        notificar("El motivo es obligatorio (mínimo 3 caracteres)", "error", "VALIDACION");
        resolver(null);
      } else {
        resolver(ok ? { ok: true, motivo } : null);
      }
    });
    dlg.querySelectorAll("button").forEach((b) =>
      b.addEventListener("click", () => { dlg.returnValue = b.value; dlg.close(); }));
    dlg.showModal();
  });
}

/* ---------- formatos ---------- */
function fecha(iso) {
  if (!iso) return "—";
  const [a, m, d] = iso.slice(0, 10).split("-");
  return `${d}/${m}/${a}`;
}

function fechaHora(txt) {
  if (!txt) return "—";
  return txt.replace("T", " ").slice(0, 16);
}

function badgeEstado(estado) {
  const clase = { DISPONIBLE: "disponible", ASIGNADO: "asignado", ENTREGADO: "entregado" }[estado] || "";
  return `<span class="badge badge-${clase}">${esc(estado || "")}</span>`;
}

function badgeUbicacion(ubi) {
  return `<span class="badge badge-ubicacion">${esc(ubi || "")}</span>`;
}

/* ---------- tabla ---------- */
function filasTabla(columnas, items, mensajeVacio = "Sin registros para este filtro") {
  if (!items.length) {
    return `<tr><td class="vacio" colspan="${columnas}">${esc(mensajeVacio)}</td></tr>`;
  }
  return "";
}

/* ---------- filtros instantáneos (URL espejo) ---------- */
function paramsFiltros(raiz = document) {
  const params = new URLSearchParams();
  $$("[data-filtro]", raiz).forEach((campo) => {
    if (campo.value) params.set(campo.dataset.filtro, campo.value);
  });
  return params;
}

function enlazarFiltros(raiz, recargar) {
  let reloj = null;
  $$("[data-filtro]", raiz).forEach((campo) => {
    const evento = campo.tagName === "SELECT" || campo.type === "date" ? "change" : "input";
    campo.addEventListener(evento, () => {
      clearTimeout(reloj);
      reloj = setTimeout(() => {
        const params = paramsFiltros(raiz);
        history.replaceState(null, "", `${location.pathname}${params.size ? `?${params}` : ""}`);
        recargar(params);
      }, 250);
    });
  });
  return paramsFiltros(raiz);
}

function cargarFiltrosDesdeURL(raiz = document) {
  const params = new URLSearchParams(location.search);
  $$("[data-filtro]", raiz).forEach((campo) => {
    if (params.has(campo.dataset.filtro)) campo.value = params.get(campo.dataset.filtro);
  });
  return params;
}

/* ---------- paginación ---------- */
function paginar(caja, datos, alCambiar) {
  if (!caja) return;
  const { pagina, paginas, total } = datos;
  caja.innerHTML = `
    <span>${total} registro${total === 1 ? "" : "s"}</span>
    <button class="btn btn-sm" ${pagina <= 1 ? "disabled" : ""} data-pag="${pagina - 1}">◂ Ant.</button>
    <span>${pagina} / ${paginas}</span>
    <button class="btn btn-sm" ${pagina >= paginas ? "disabled" : ""} data-pag="${pagina + 1}">Sig. ▸</button>`;
  $$("button[data-pag]", caja).forEach((b) =>
    b.addEventListener("click", () => alCambiar(Number(b.dataset.pag))));
}

/* ---------- selects encadenados (Estado → Municipio) ---------- */
async function cargarEstados(selectEstado) {
  const { items } = await api("/catalogos/estados");
  selectEstado.innerHTML = `<option value="">Seleccione estado…</option>` +
    items.map((e) => `<option value="${e.id}">${esc(e.nombre)}</option>`).join("");
}

async function cargarMunicipios(selectMunicipio, estadoId, valorNombre = false) {
  selectMunicipio.disabled = !estadoId;
  selectMunicipio.innerHTML = `<option value="">${estadoId ? "Seleccione municipio…" : "Elija un estado"}</option>`;
  if (!estadoId) return;
  const { items } = await api(`/catalogos/municipios?estado_id=${estadoId}`);
  // valorNombre: los filtros comparan `v_motor.municipio` (nombre); los formularios
  // necesitan el id. Se decide en cada llamada.
  selectMunicipio.innerHTML += items.map((m) =>
    `<option value="${esc(valorNombre ? m.nombre : m.id)}">${esc(m.nombre)}</option>`).join("");
}

/* ---------- listado compartido de motores (tablero e inventario) ---------- */
function filaMotor(m) {
  return `<tr>
    <td><a href="/motores/${encodeURIComponent(m.serial)}">${esc(m.serial)}</a></td>
    <td>${esc(m.modelo)}</td>
    <td>${badgeEstado(m.estado)}</td>
    <td>${badgeUbicacion(m.ubicacion_fisica)}</td>
    <td class="tenue">${esc(m.beneficiario_nombre || "—")}</td>
    <td class="tenue">${esc(m.conppa_nombre || "—")}</td>
    <td class="tenue">${esc(m.numero_acta || "—")}</td>
    <td class="tenue">${fecha(m.fecha_salida)}</td>
  </tr>`;
}

async function listarMotores({ params, pagina = 1, orden = "serial", direccion = "ASC",
                               cuerpo = "#cuerpo-motores", paginacion = "#paginacion" }) {
  const q = new URLSearchParams(params);
  q.set("pagina", String(pagina));
  q.set("orden", orden);
  q.set("direccion", direccion);
  const datos = await api(`/motores?${q.toString()}`);
  const caja = $(cuerpo);
  if (caja) {
    caja.innerHTML = datos.items.length
      ? datos.items.map(filaMotor).join("")
      : filasTabla(8, datos.items);
  }
  paginar($(paginacion), datos, (p) =>
    listarMotores({ params, pagina: p, orden, direccion, cuerpo, paginacion }).catch(notificarError));
  return datos;
}

async function iniciarListadoMotores() {
  const raiz = $("#zona-motores");
  let orden = "serial", direccion = "ASC";
  const recargar = (pagina = 1) =>
    listarMotores({ params: paramsFiltros(raiz), pagina, orden, direccion }).catch(notificarError);

  cargarFiltrosDesdeURL(raiz);
  enlazarFiltros(raiz, () => recargar(1));

  // Los chips de estado pintan el input oculto #filtro-estado (data-filtro="estado")
  const selEstado = $("#filtro-estado");
  const pintarChips = () => {
    const valor = selEstado ? selEstado.value : "";
    $$(".tab-estado", raiz).forEach((t) =>
      t.classList.toggle("activo", (t.dataset.estado || "") === valor));
  };
  $$(".tab-estado", raiz).forEach((tab) => tab.addEventListener("click", () => {
    if (!selEstado) return;
    selEstado.value = tab.dataset.estado || "";
    pintarChips();
    // por enlazarFiltros: espeja ?estado=… en la URL y recarga (250 ms)
    selEstado.dispatchEvent(new Event("input", { bubbles: true }));
  }));
  pintarChips();                      // respeta ?estado=… en la URL

  $$("th.ordenable", raiz).forEach((th) => th.addEventListener("click", () => {
    if (orden === th.dataset.orden) direccion = direccion === "ASC" ? "DESC" : "ASC";
    else { orden = th.dataset.orden; direccion = "ASC"; }
    recargar(1);
  }));

  recargar(1);
}

/* ---------- menú lateral (sidebar) ---------- */
/* Los módulos de filtros del sidebar (paneles Beneficiarios/Motores/Fechas y
   chips) se eliminaron a petición del usuario (2026-10-13): el Inventario
   conserva su propia barra de filtros y el consolidado se emite sin filtros. */
function rutaConsolidado() { return "/api/v1/reportes/consolidado.pdf"; }

function emitirReporte() { location.href = rutaConsolidado(); }

async function iniciarSidebar() {
  if (!$("#sidebar")) return;
  /* avatar con iniciales del usuario en el bloque de sesión (sidebar estático) */
  const nombre = $(".sesion-nombre")?.textContent.trim();
  const sesion = $(".sesion");
  if (nombre && sesion) {
    const avatar = document.createElement("span");
    avatar.className = "sesion-avatar";
    avatar.setAttribute("aria-hidden", "true");
    avatar.textContent = nombre.split(/\s+/).slice(0, 2)
      .map((p) => p[0]).join("").toUpperCase();
    sesion.prepend(avatar);
  }
}

/* ---------- tablero: tarjetas KPI + modelos + actividad (docs/02 §2) ---------- */
/* Cuatro indicadores: Total, Disponibles, Asignados y Entregados. Antes faltaba
   Entregados (323 motores invisibles) y la barra de Total era un 100% fijo sin
   significado; ahora cada barra mide la cuota real sobre el parque. */
function pintarTarjetasTablero(dash) {
  const caja = $("#kpis");
  if (!caja) return;
  const t = dash.totales;
  const cuota = (n) => (t.motores > 0 ? (n / t.motores) * 100 : 0);
  const kpis = [
    { n: t.motores, et: "Motores", sub: "parque total", clase: "total", p: 100 },
    { n: t.disponibles, et: "Disponibles", clase: "disponibles", p: cuota(t.disponibles) },
    { n: t.asignados, et: "Asignados", clase: "asignados", p: cuota(t.asignados) },
    { n: t.entregados, et: "Entregados", clase: "entregados", p: cuota(t.entregados) },
  ];
  caja.innerHTML = kpis.map((k) => `
    <article class="kpi kpi--${k.clase}">
      <span class="etiqueta">${k.et}</span>
      <span class="valor">${k.n ?? 0}</span>
      <span class="pista" aria-hidden="true"><i style="width:${k.p.toFixed(1)}%"></i></span>
      <span class="sub">${k.sub ?? `${k.p.toFixed(1)}% del parque`}</span>
    </article>`).join("");
}

/* Modelos como barras horizontales: 16 filas planas casi todas en 0 no decían
   nada; con escala relativa se lee de un vistazo qué modelo concentra el parque. */
function pintarModelosTablero(modelos) {
  const caja = $("#modelos");
  if (!caja) return;
  if (!modelos.length) {
    caja.innerHTML = `<p class="vacio">Sin modelos registrados</p>`;
    return;
  }
  const max = Math.max(...modelos.map((m) => m.n), 1);
  caja.innerHTML = `<ol class="barras">` + modelos.map((m) => `
    <li class="barra">
      <span class="barra-nombre" title="${esc(m.valor)}">${esc(m.valor)}</span>
      <span class="barra-pista" aria-hidden="true"><i style="width:${((m.n / max) * 100).toFixed(1)}%"></i></span>
      <span class="barra-valor">${m.n}</span>
    </li>`).join("") + `</ol>`;
}

/* Actividad reciente: llena el hueco derecho del tablero con datos que el
   backend ya entregaba (8 últimos eventos) y que antes se ignoraban. */
function pintarActividadTablero(recientes) {
  const caja = $("#actividad");
  if (!caja) return;
  if (!recientes.length) {
    caja.innerHTML = `<p class="vacio">Sin actividad registrada</p>`;
    return;
  }
  caja.innerHTML = `<ul class="actividad">` + recientes.map((e) => `
    <li class="actividad-item">
      <span class="actividad-marca" aria-hidden="true"></span>
      <div class="actividad-cuerpo">
        <p class="actividad-linea">
          <strong>${esc(e.tipo)}</strong>
          <span class="actividad-serial">${esc(e.serial || "—")}</span>
          ${e.estado_nuevo ? badgeEstado(e.estado_nuevo) : ""}
        </p>
        <p class="actividad-meta">${fechaHora(e.fecha_hora)} · ${esc(e.actor || "—")}</p>
      </div>
    </li>`).join("") + `</ul>`;
}

async function iniciarTablero() {
  try {
    /* Un solo llamado: /dashboard/resumen ya trae totales, por_modelo y
       recientes, así que /tablero deja de ser necesario en esta pantalla. */
    const dash = await api("/dashboard/resumen");
    pintarTarjetasTablero(dash);
    pintarModelosTablero(dash.por_modelo || []);
    pintarActividadTablero(dash.recientes || []);
  } catch (err) {
    notificarError(err);
  }
}

document.addEventListener("DOMContentLoaded", iniciarSidebar);
