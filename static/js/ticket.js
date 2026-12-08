document.getElementById("btn-imprimir").addEventListener("click", () => window.print());
if (document.body.dataset.imprimir === "1") {
  window.addEventListener("load", () => setTimeout(() => window.print(), 300));
}
