// Trabaja+ — JavaScript mínimo para que la página cargue rápido en celulares.
document.addEventListener("DOMContentLoaded", function () {
  // Menú en celular
  var boton = document.querySelector(".menu-boton");
  var menu = document.querySelector("nav.menu");
  if (boton && menu) {
    boton.addEventListener("click", function () {
      var abierto = menu.classList.toggle("abierto");
      boton.setAttribute("aria-expanded", abierto ? "true" : "false");
    });
  }

  // Los filtros se aplican apenas se cambia un desplegable
  document.querySelectorAll("form.filtros select").forEach(function (sel) {
    sel.addEventListener("change", function () { sel.form.submit(); });
  });

  // Pedir confirmación en acciones que no se pueden deshacer
  document.querySelectorAll("form[data-confirmar]").forEach(function (f) {
    f.addEventListener("submit", function (e) {
      if (!window.confirm(f.getAttribute("data-confirmar"))) e.preventDefault();
    });
  });

  // Botón para guardar el CV como PDF
  var imprimir = document.querySelector("[data-imprimir]");
  if (imprimir) imprimir.addEventListener("click", function () { window.print(); });

  // Contador de caracteres en textareas con límite
  document.querySelectorAll("textarea[maxlength]").forEach(function (t) {
    var c = document.createElement("div");
    c.className = "ayuda";
    t.insertAdjacentElement("afterend", c);
    var act = function () { c.textContent = t.value.length + " / " + t.getAttribute("maxlength") + " caracteres"; };
    t.addEventListener("input", act); act();
  });
});
