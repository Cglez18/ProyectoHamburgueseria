// Panel del cocinero: pedidos pendientes y vista de parrilla.
const vistos = new Set();
let primeraCarga = true;

function tarjetaCocina(p) {
  const pendiente = p.estado === "Pendiente";
  const boton = pendiente
    ? el("button", { class: "btn btn-mostaza btn-bloque", "data-accion": "parrilla", "data-id": p.id,
        text: "Enviar a parrilla", onclick: () => cambiar(p.id, "En preparación") })
    : el("button", { class: "btn btn-verde btn-bloque", "data-accion": "listo", "data-id": p.id,
        text: "✔ Marcar como listo", onclick: () => cambiar(p.id, "Listo") });
  const esNuevo = !primeraCarga && !vistos.has(p.id);
  vistos.add(p.id);
  return el("div", { class: `tarjeta ${claseEstado(p.estado)}${esNuevo ? " nuevo" : ""}`, id: "pedido-" + p.id },
    el("div", { class: "tarjeta-top" },
      el("span", { class: "folio", text: "#" + p.folio }),
      el("span", { class: "hora", text: hora(p.creado_en) + (p.cliente ? " · " + p.cliente : "") })),
    listaProductos(p, false),
    boton);
}

async function cambiar(id, estado) {
  try {
    const r = await api(`/api/pedidos/${id}/estado`, { method: "POST", body: { estado } });
    toast(r.mensaje, "exito");
  } catch (e) {
    toast(e.message, "error");
  }
  cargar();
}

async function cargar() {
  try {
    const { pedidos } = await api("/api/pedidos");
    const pend = pedidos.filter((p) => p.estado === "Pendiente");
    const parr = pedidos.filter((p) => p.estado === "En preparación");
    const hayNuevos = !primeraCarga && pend.some((p) => !vistos.has(p.id));
    pintar("col-pendientes", pend, "No hay pedidos pendientes");
    pintar("col-parrilla", parr, "La parrilla está libre");
    document.getElementById("n-pendientes").textContent = pend.length;
    document.getElementById("n-parrilla").textContent = parr.length;
    if (hayNuevos) { sonido(); toast("Nuevo pedido recibido", "aviso"); }
    primeraCarga = false;
  } catch (e) {
    toast(e.message, "error");
  }
}

function pintar(id, lista, vacio) {
  const cont = document.getElementById(id);
  cont.replaceChildren(...(lista.length ? lista.map(tarjetaCocina) : [el("div", { class: "vacia", text: vacio })]));
}

cargar();
setInterval(cargar, 3000);
