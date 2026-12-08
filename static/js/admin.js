// Panel del administrador.
const estado = {
  menu: null,
  categoria: "Hamburguesas",
  carrito: [],          // {producto, cantidad, termino, extras:[{id,nombre,precio}], sin:[], notas}
  productoModal: null,
  ultimoAviso: null,
  listos: new Set(),
};

// ------------------------------------------------------------------ pestañas
document.querySelectorAll(".pestana").forEach((b) =>
  b.addEventListener("click", () => mostrarVista(b.dataset.vista)));

function mostrarVista(nombre) {
  document.querySelectorAll(".pestana").forEach((b) => b.classList.toggle("activa", b.dataset.vista === nombre));
  document.querySelectorAll(".vista").forEach((v) => v.classList.toggle("oculto", v.id !== "vista-" + nombre));
  if (nombre === "activos") cargarActivos();
  if (nombre === "productos") cargarProductos();
  if (nombre === "ventas") consultarVentas();
}

// ------------------------------------------------------------------ menú
async function cargarMenu() {
  estado.menu = await api("/api/menu");
  const cats = document.getElementById("categorias");
  cats.replaceChildren(...estado.menu.categorias.map((c) =>
    el("button", { class: "cat-btn" + (c === estado.categoria ? " activa" : ""), text: c,
      onclick: () => { estado.categoria = c; cargarMenuVista(); } })));
  pintarProductos();
  pintarFormasPago();
}
function cargarMenuVista() {
  document.querySelectorAll(".cat-btn").forEach((b) => b.classList.toggle("activa", b.textContent === estado.categoria));
  pintarProductos();
}

function pintarProductos() {
  const grid = document.getElementById("productos-grid");
  const lista = estado.menu.productos.filter((p) => p.categoria === estado.categoria);
  grid.replaceChildren(...lista.map((p) =>
    el("button", { class: "producto", "data-producto": p.nombre, onclick: () => elegirProducto(p) },
      el("span", { class: "nombre", text: p.nombre }),
      el("span", { class: "desc", text: p.descripcion }),
      el("span", { class: "precio", text: pesos(p.precio) }))));
  if (!lista.length) grid.replaceChildren(el("div", { class: "vacia", text: "No hay productos en esta categoría" }));
}

function esHamburguesa(p) { return p.categoria === "Hamburguesas" || p.categoria === "Combos"; }

function elegirProducto(p) {
  if (!esHamburguesa(p)) {
    agregarAlCarrito({ producto: p, cantidad: 1, termino: null, extras: [], sin: [], notas: "" });
    return;
  }
  abrirModal(p);
}

// ------------------------------------------------------------------ modal de personalización (RP-02, RP-03, RP-04)
function abrirModal(p) {
  estado.productoModal = p;
  document.getElementById("modal-titulo").textContent = p.nombre + " · " + pesos(p.precio);
  document.getElementById("modal-desc").textContent = p.descripcion;
  document.getElementById("modal-termino").classList.toggle("oculto", !p.requiere_termino);
  document.getElementById("opc-termino").replaceChildren(...estado.menu.terminos.map((t) =>
    el("label", null, el("input", { type: "radio", name: "termino", value: t }), t)));
  document.getElementById("opc-extras").replaceChildren(...estado.menu.extras.map((e) =>
    el("label", null, el("input", { type: "checkbox", name: "extra", value: e.id }), `${e.nombre} (+${pesos(e.precio)})`)));
  document.getElementById("opc-sin").replaceChildren(...estado.menu.ingredientes.map((i) =>
    el("label", null, el("input", { type: "checkbox", name: "sin", value: i }), "Sin " + i.toLowerCase())));
  document.getElementById("modal-notas").value = "";
  document.getElementById("modal-cantidad").value = 1;
  mostrarError("error-modal", "");
  document.getElementById("modal").classList.remove("oculto");
}

function cerrarModal() { document.getElementById("modal").classList.add("oculto"); }

document.getElementById("btn-modal-cancelar").addEventListener("click", cerrarModal);
document.getElementById("btn-modal-agregar").addEventListener("click", () => {
  const p = estado.productoModal;
  const termino = document.querySelector('input[name="termino"]:checked');
  if (p.requiere_termino && !termino) { mostrarError("error-modal", "Elige el término de la carne."); return; }
  const cantidad = Number(document.getElementById("modal-cantidad").value);
  if (!Number.isInteger(cantidad) || cantidad < 1 || cantidad > 50) {
    mostrarError("error-modal", "La cantidad debe estar entre 1 y 50."); return;
  }
  const ids = [...document.querySelectorAll('input[name="extra"]:checked')].map((i) => Number(i.value));
  agregarAlCarrito({
    producto: p, cantidad,
    termino: termino ? termino.value : null,
    extras: estado.menu.extras.filter((e) => ids.includes(e.id)),
    sin: [...document.querySelectorAll('input[name="sin"]:checked')].map((i) => i.value),
    notas: document.getElementById("modal-notas").value.trim(),
  });
  cerrarModal();
});

// ------------------------------------------------------------------ carrito (RF-03, RF-04)
function clave(l) {
  return JSON.stringify([l.producto.id, l.termino, l.extras.map((e) => e.id).sort(), [...l.sin].sort(), l.notas]);
}
function agregarAlCarrito(linea) {
  const igual = estado.carrito.find((l) => clave(l) === clave(linea));
  if (igual) igual.cantidad = Math.min(50, igual.cantidad + linea.cantidad);
  else estado.carrito.push(linea);
  pintarCarrito();
}
function subtotal(l) { return (l.producto.precio + l.extras.reduce((s, e) => s + e.precio, 0)) * l.cantidad; }
function totalCarrito() { return estado.carrito.reduce((s, l) => s + subtotal(l), 0); }

function pintarCarrito() {
  const ul = document.getElementById("lineas");
  if (!estado.carrito.length) {
    ul.replaceChildren(el("li", { class: "vacio", text: "Agrega productos del menú" }));
  } else {
    ul.replaceChildren(...estado.carrito.map((l, i) =>
      el("li", null,
        el("div", { class: "linea-top" },
          el("span", { text: `${l.cantidad} x ${l.producto.nombre}` }),
          el("span", { text: pesos(subtotal(l)) })),
        l.termino ? el("div", { class: "linea-det", text: l.termino }) : null,
        l.extras.length ? el("div", { class: "linea-det", text: "+ " + l.extras.map((e) => e.nombre).join(", ") }) : null,
        l.sin.length ? el("div", { class: "linea-det", text: "Sin: " + l.sin.join(", ") }) : null,
        l.notas ? el("div", { class: "linea-det", text: "Nota: " + l.notas }) : null,
        el("div", { class: "linea-ctrl" },
          el("button", { text: "−", title: "Quitar uno", onclick: () => cambiarCantidad(i, -1) }),
          el("span", { text: l.cantidad }),
          el("button", { text: "+", title: "Agregar uno", onclick: () => cambiarCantidad(i, 1) }),
          el("button", { class: "quitar", text: "Quitar", onclick: () => { estado.carrito.splice(i, 1); pintarCarrito(); } })))));
  }
  document.getElementById("total").textContent = pesos(totalCarrito());
  actualizarCambio();
}
function cambiarCantidad(i, delta) {
  const l = estado.carrito[i];
  l.cantidad = Math.max(1, Math.min(50, l.cantidad + delta));
  pintarCarrito();
}

// ------------------------------------------------------------------ forma de pago (RF-05)
function pintarFormasPago() {
  document.getElementById("formas-pago").replaceChildren(...estado.menu.formas_pago.map((f) =>
    el("label", null, el("input", { type: "radio", name: "pago", value: f, onchange: actualizarCambio }), f)));
}
function formaPago() {
  const r = document.querySelector('input[name="pago"]:checked');
  return r ? r.value : null;
}
function actualizarCambio() {
  const efectivo = formaPago() === "Efectivo";
  document.getElementById("efectivo-caja").classList.toggle("oculto", !efectivo);
  const recibido = Math.round(Number(document.getElementById("recibido").value || 0) * 100);
  const cambio = recibido - totalCarrito();
  document.getElementById("cambio").textContent = cambio >= 0 ? pesos(cambio) : "Falta " + pesos(-cambio);
}
document.getElementById("recibido").addEventListener("input", actualizarCambio);

function limpiarPedido() {
  estado.carrito = [];
  document.getElementById("cliente").value = "";
  document.getElementById("recibido").value = "";
  document.querySelectorAll('input[name="pago"]').forEach((r) => (r.checked = false));
  mostrarError("error-pedido", "");
  pintarCarrito();
}
document.getElementById("btn-limpiar").addEventListener("click", limpiarPedido);

// ------------------------------------------------------------------ confirmar pedido (RF-06)
document.getElementById("btn-confirmar").addEventListener("click", async () => {
  mostrarError("error-pedido", "");
  if (!estado.carrito.length) { mostrarError("error-pedido", "El pedido debe tener al menos un producto."); return; }
  const forma = formaPago();
  if (!forma) { mostrarError("error-pedido", "Selecciona una forma de pago: Efectivo, Tarjeta o Transferencia."); return; }
  const recibido = document.getElementById("recibido").value;
  if (forma === "Efectivo") {
    if (recibido === "") { mostrarError("error-pedido", "Captura con cuánto paga el cliente."); return; }
    if (Math.round(Number(recibido) * 100) < totalCarrito()) { mostrarError("error-pedido", "El monto recibido es menor al total."); return; }
  }
  const boton = document.getElementById("btn-confirmar");
  boton.disabled = true;
  // La ventana del ticket se abre en el clic para que el navegador no la bloquee
  const ventana = window.open("", "_blank");
  try {
    const r = await api("/api/pedidos", {
      method: "POST",
      body: {
        cliente: document.getElementById("cliente").value,
        forma_pago: forma,
        recibido: forma === "Efectivo" ? recibido : null,
        productos: estado.carrito.map((l) => ({
          producto_id: l.producto.id, cantidad: l.cantidad, termino: l.termino,
          extras: l.extras.map((e) => e.id), sin_ingredientes: l.sin, notas: l.notas,
        })),
      },
    });
    toast(r.mensaje + (r.cambio !== null ? " Cambio: " + pesos(r.cambio) : ""), "exito", 6000);
    if (ventana) ventana.location = `/ticket/${r.id}?imprimir=1`;
    limpiarPedido();
  } catch (e) {
    if (ventana) ventana.close();
    mostrarError("error-pedido", e.message);
  } finally {
    boton.disabled = false;
  }
});

// ------------------------------------------------------------------ pedidos activos (RF-08, RF-10)
async function cargarActivos() {
  try {
    const { pedidos } = await api("/api/pedidos");
    const cont = document.getElementById("lista-activos");
    const listos = pedidos.filter((p) => p.estado === "Listo");
    const badge = document.getElementById("badge-listos");
    badge.textContent = listos.length;
    badge.classList.toggle("oculto", listos.length === 0);
    if (!pedidos.length) { cont.replaceChildren(el("div", { class: "vacia", text: "No hay pedidos activos" })); return; }
    // primero los listos para entregar
    pedidos.sort((a, b) => (b.estado === "Listo") - (a.estado === "Listo") || a.id - b.id);
    cont.replaceChildren(...pedidos.map((p) =>
      el("div", { class: "tarjeta " + claseEstado(p.estado), id: "activo-" + p.id },
        el("div", { class: "tarjeta-top" },
          el("span", { class: "folio", text: "#" + p.folio }),
          el("span", { class: "estado " + claseEstado(p.estado), text: p.estado })),
        el("div", { class: "hora", text: hora(p.creado_en) + (p.cliente ? " · " + p.cliente : "") + " · " + p.forma_pago }),
        listaProductos(p, true),
        el("div", { class: "total-fila" }, el("span", { text: "Total" }), el("strong", { text: pesos(p.total) })),
        el("div", { class: "fila-botones" },
          p.estado === "Listo"
            ? el("button", { class: "btn btn-verde", "data-accion": "entregar", "data-id": p.id, text: "Entregar al cliente",
                onclick: () => entregar(p.id) })
            : el("span", { class: "nota", text: p.estado === "Pendiente" ? "Esperando a cocina…" : "En la parrilla…" }),
          el("a", { class: "btn btn-claro btn-sm", href: `/ticket/${p.id}`, target: "_blank", text: "Tickets" })))));
  } catch (e) {
    toast(e.message, "error");
  }
}

async function entregar(id) {
  try {
    const r = await api(`/api/pedidos/${id}/estado`, { method: "POST", body: { estado: "Entregado" } });
    toast(r.mensaje, "exito");
  } catch (e) {
    toast(e.message, "error");
  }
  cargarActivos();
}

// ------------------------------------------------------------------ avisos de pedido listo (RF-09)
async function revisarAvisos() {
  try {
    const url = estado.ultimoAviso === null ? "/api/avisos" : `/api/avisos?desde=${estado.ultimoAviso}`;
    const r = await api(url);
    estado.ultimoAviso = r.ultimo_id;
    for (const a of r.avisos) {
      toast(`🍔 ¡Pedido #${a.folio} listo para entregar!${a.cliente ? " (" + a.cliente + ")" : ""}`, "aviso", 8000);
      sonido();
    }
    if (r.avisos.length || !document.getElementById("vista-activos").classList.contains("oculto")) cargarActivos();
    else if (r.avisos.length === 0) actualizarBadge();
  } catch (e) { /* se reintenta en 3 s */ }
}
async function actualizarBadge() {
  try {
    const { pedidos } = await api("/api/pedidos");
    const n = pedidos.filter((p) => p.estado === "Listo").length;
    const badge = document.getElementById("badge-listos");
    badge.textContent = n;
    badge.classList.toggle("oculto", n === 0);
  } catch (e) { /* nada */ }
}

// ------------------------------------------------------------------ productos (RF-02)
async function cargarProductos() {
  const sel = document.getElementById("prod-categoria");
  if (!sel.options.length) sel.replaceChildren(...estado.menu.categorias.map((c) => el("option", { value: c, text: c })));
  const { productos } = await api("/api/productos");
  document.querySelector("#tabla-productos tbody").replaceChildren(...productos.map((p) =>
    el("tr", { class: p.activo ? "" : "inactivo" },
      el("td", { text: p.nombre }), el("td", { text: p.categoria }), el("td", { text: pesos(p.precio) }),
      el("td", { text: p.activo ? "Activo" : "De baja" }),
      el("td", null,
        el("button", { class: "btn btn-sm btn-claro", text: "Editar", onclick: () => editarProducto(p) }), " ",
        p.activo
          ? el("button", { class: "btn btn-sm btn-claro", text: "Dar de baja", onclick: () => bajaProducto(p) })
          : el("button", { class: "btn btn-sm btn-claro", text: "Reactivar", onclick: () => guardarProducto(p.id, { ...datosProducto(p), activo: true }) })))));
}
function datosProducto(p) {
  return { nombre: p.nombre, categoria: p.categoria, precio: (p.precio / 100).toFixed(2), descripcion: p.descripcion, requiere_termino: !!p.requiere_termino };
}
function editarProducto(p) {
  document.getElementById("form-producto-titulo").textContent = "Editar producto";
  document.getElementById("prod-id").value = p.id;
  document.getElementById("prod-nombre").value = p.nombre;
  document.getElementById("prod-categoria").value = p.categoria;
  document.getElementById("prod-precio").value = (p.precio / 100).toFixed(2);
  document.getElementById("prod-descripcion").value = p.descripcion;
  document.getElementById("prod-termino").checked = !!p.requiere_termino;
}
function limpiarFormProducto() {
  document.getElementById("form-producto").reset();
  document.getElementById("prod-id").value = "";
  document.getElementById("form-producto-titulo").textContent = "Agregar producto";
  mostrarError("error-producto", "");
}
async function guardarProducto(id, datos) {
  try {
    const r = id
      ? await api(`/api/productos/${id}`, { method: "PUT", body: datos })
      : await api("/api/productos", { method: "POST", body: datos });
    toast(r.mensaje, "exito");
    limpiarFormProducto();
    await cargarProductos();
    await cargarMenu();
  } catch (e) {
    mostrarError("error-producto", e.message);
  }
}
async function bajaProducto(p) {
  try {
    const r = await api(`/api/productos/${p.id}`, { method: "DELETE", body: {} });
    toast(r.mensaje, "exito");
    await cargarProductos();
    await cargarMenu();
  } catch (e) { toast(e.message, "error"); }
}
document.getElementById("form-producto").addEventListener("submit", (ev) => {
  ev.preventDefault();
  mostrarError("error-producto", "");
  guardarProducto(document.getElementById("prod-id").value, {
    nombre: document.getElementById("prod-nombre").value,
    categoria: document.getElementById("prod-categoria").value,
    precio: document.getElementById("prod-precio").value,
    descripcion: document.getElementById("prod-descripcion").value,
    requiere_termino: document.getElementById("prod-termino").checked,
  });
});
document.getElementById("btn-cancelar-producto").addEventListener("click", limpiarFormProducto);

// ------------------------------------------------------------------ ventas e historial (RF-11)
function iso(d) { return d.toLocaleDateString("en-CA"); }
function ponerRango(desde, hasta) {
  document.getElementById("f-desde").value = iso(desde);
  document.getElementById("f-hasta").value = iso(hasta);
  consultarVentas();
}
document.getElementById("btn-hoy").addEventListener("click", () => ponerRango(new Date(), new Date()));
document.getElementById("btn-semana").addEventListener("click", () => { const d = new Date(); d.setDate(d.getDate() - 6); ponerRango(d, new Date()); });
document.getElementById("btn-mes").addEventListener("click", () => { const d = new Date(); ponerRango(new Date(d.getFullYear(), d.getMonth(), 1), d); });
document.getElementById("btn-consultar").addEventListener("click", consultarVentas);

async function consultarVentas() {
  const fd = document.getElementById("f-desde"), fh = document.getElementById("f-hasta");
  if (!fd.value) fd.value = iso(new Date());
  if (!fh.value) fh.value = iso(new Date());
  mostrarError("error-ventas", "");
  try {
    const q = `desde=${fd.value}&hasta=${fh.value}`;
    const [v, h] = await Promise.all([api("/api/ventas?" + q), api("/api/historial?" + q)]);
    document.getElementById("k-periodo").textContent = pesos(v.total_periodo);
    document.getElementById("k-periodo-n").textContent = `${v.pedidos_periodo} pedidos entregados`;
    document.getElementById("k-promedio").textContent = pesos(v.pedidos_periodo ? Math.round(v.total_periodo / v.pedidos_periodo) : 0);
    document.getElementById("k-total").textContent = pesos(v.total_historico);
    document.getElementById("k-total-n").textContent = `${v.pedidos_historico} pedidos en total`;
    const filas = (lista, k) => lista.length
      ? lista.map((r) => el("tr", null, el("td", { text: r[k] }), el("td", { text: r.pedidos }), el("td", { text: pesos(r.total) })))
      : [el("tr", null, el("td", { colspan: 3, class: "nota", text: "Sin ventas en el periodo" }))];
    document.querySelector("#tabla-dias tbody").replaceChildren(...filas(v.por_dia, "fecha"));
    document.querySelector("#tabla-pagos tbody").replaceChildren(...filas(v.por_forma_pago, "forma_pago"));
    document.querySelector("#tabla-historial tbody").replaceChildren(...(h.pedidos.length ? h.pedidos.map((p) =>
      el("tr", null,
        el("td", { text: "#" + p.folio }), el("td", { text: p.creado_en.slice(0, 16) }), el("td", { text: p.cliente || "—" }),
        el("td", { text: p.forma_pago }), el("td", { text: pesos(p.total) }),
        el("td", null, el("span", { class: "estado " + claseEstado(p.estado), text: p.estado })),
        el("td", null, el("button", { class: "btn btn-sm btn-claro", text: "Ver", onclick: () => verDetalle(p) }))))
      : [el("tr", null, el("td", { colspan: 7, class: "nota", text: "Sin pedidos en el periodo" }))]));
  } catch (e) {
    mostrarError("error-ventas", e.message);
  }
}

function verDetalle(p) {
  document.getElementById("detalle-contenido").replaceChildren(
    el("h2", { text: `Pedido #${p.folio}` }),
    el("p", { class: "nota", text: `${p.creado_en} · ${p.cliente || "Sin nombre"} · ${p.forma_pago}` }),
    listaProductos(p, true),
    el("div", { class: "total-fila" }, el("span", { text: "Total" }), el("strong", { text: pesos(p.total) })),
    el("h4", { text: "Trazabilidad" }),
    el("table", { class: "tabla" },
      el("thead", null, el("tr", null, el("th", { text: "Fecha" }), el("th", { text: "Cambio" }), el("th", { text: "Usuario" }))),
      el("tbody", null, p.historial.map((h) => el("tr", null,
        el("td", { text: h.fecha }), el("td", { text: (h.estado_antes ? h.estado_antes + " → " : "") + h.estado_nuevo }),
        el("td", { text: h.usuario }))))));
  document.getElementById("modal-detalle").classList.remove("oculto");
}
document.getElementById("btn-cerrar-detalle").addEventListener("click", () =>
  document.getElementById("modal-detalle").classList.add("oculto"));

// ------------------------------------------------------------------ arranque
cargarMenu().then(pintarCarrito).catch((e) => toast(e.message, "error"));
revisarAvisos();
setInterval(revisarAvisos, 3000);
