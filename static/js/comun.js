// Funciones compartidas por los dos paneles.
// Todo el texto que viene del servidor se pone con textContent (nunca innerHTML) para evitar XSS.

function el(tag, attrs, ...hijos) {
  const e = document.createElement(tag);
  if (attrs) {
    for (const [k, v] of Object.entries(attrs)) {
      if (v === undefined || v === null || v === false) continue;
      if (k === "class") e.className = v;
      else if (k === "text") e.textContent = v;
      else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v === true ? "" : v);
    }
  }
  for (const h of hijos.flat()) {
    if (h === null || h === undefined || h === false) continue;
    e.appendChild(typeof h === "string" || typeof h === "number" ? document.createTextNode(String(h)) : h);
  }
  return e;
}

function pesos(centavos) {
  if (centavos === null || centavos === undefined) return "";
  return "$" + (centavos / 100).toLocaleString("es-MX", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function hora(fecha) { return (fecha || "").slice(11, 16); }

function claseEstado(estado) {
  return {
    "Pendiente": "e-pendiente", "En preparación": "e-preparacion",
    "Listo": "e-listo", "Entregado": "e-entregado",
  }[estado] || "";
}

async function api(url, opciones = {}) {
  const conf = { headers: {}, credentials: "same-origin", ...opciones };
  if (conf.body !== undefined && typeof conf.body !== "string") {
    conf.headers["Content-Type"] = "application/json";
    conf.body = JSON.stringify(conf.body);
  }
  let resp;
  try {
    resp = await fetch(url, conf);
  } catch (e) {
    throw new Error("No hay conexión con el servidor. Revisa tu red e intenta de nuevo.");
  }
  if (resp.status === 401) {
    window.location.href = "/login";
    throw new Error("Tu sesión terminó.");
  }
  let datos = {};
  try { datos = await resp.json(); } catch (e) { /* respuesta vacía */ }
  if (!resp.ok) throw new Error(datos.error || "Ocurrió un error.");
  return datos;
}

function toast(mensaje, tipo = "", ms = 4000) {
  const caja = document.getElementById("toasts");
  const t = el("div", { class: "toast " + tipo, text: mensaje });
  caja.appendChild(t);
  setTimeout(() => t.remove(), ms);
}

let audioCtx = null;
function sonido() {
  try {
    audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
    [0, 0.25].forEach((t) => {
      const o = audioCtx.createOscillator();
      const g = audioCtx.createGain();
      o.frequency.value = 880;
      g.gain.value = 0.15;
      o.connect(g); g.connect(audioCtx.destination);
      o.start(audioCtx.currentTime + t);
      o.stop(audioCtx.currentTime + t + 0.15);
    });
  } catch (e) { /* el navegador no permite sonido todavía */ }
}

function mostrarError(id, mensaje) {
  const caja = document.getElementById(id);
  if (!mensaje) { caja.classList.add("oculto"); caja.textContent = ""; return; }
  caja.textContent = mensaje;
  caja.classList.remove("oculto");
}

// Lista de productos de un pedido (se usa en admin y cocina)
function listaProductos(pedido, conPrecios) {
  return el("ul", { class: "items" }, pedido.productos.map((d) =>
    el("li", null,
      el("div", { class: "linea-top" },
        el("span", { text: `${d.cantidad} x ${d.producto_nombre}` }),
        conPrecios ? el("span", { text: pesos(d.subtotal) }) : null),
      d.termino ? el("div", { class: "det term", text: "» " + d.termino }) : null,
      d.extras.map((e) => el("div", { class: "det", text: "+ " + e.nombre })),
      d.sin_ingredientes.map((s) => el("div", { class: "det sin", text: "SIN " + s.toUpperCase() })),
      d.notas ? el("div", { class: "det", text: "Nota: " + d.notas }) : null)));
}
