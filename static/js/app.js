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

  // ---------- Ver u ocultar la contraseña (ícono de ojo) ----------
  var OJO = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"/><circle cx="12" cy="12" r="3"/></svg>';
  var OJO_TACHADO = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 19c-7 0-11-7-11-7a18.45 18.45 0 0 1 5.06-5.94"/><path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/><path d="M14.12 14.12a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>';
  document.querySelectorAll("input[data-ver-clave]").forEach(function (campo) {
    var boton = document.createElement("button");
    boton.type = "button";
    boton.className = "ver-clave";
    boton.innerHTML = OJO;
    boton.setAttribute("aria-label", "Mostrar contraseña");
    boton.setAttribute("aria-pressed", "false");
    boton.addEventListener("click", function () {
      var visible = campo.type === "password";
      campo.type = visible ? "text" : "password";
      boton.innerHTML = visible ? OJO_TACHADO : OJO;
      boton.setAttribute("aria-label", visible ? "Ocultar contraseña" : "Mostrar contraseña");
      boton.setAttribute("aria-pressed", visible ? "true" : "false");
      campo.focus();
    });
    if (campo.parentElement.classList.contains("campo-icono")) {
      campo.insertAdjacentElement("afterend", boton);  // en la portada el campo ya es una fila con ícono
    } else {
      var caja = document.createElement("span");
      caja.className = "caja-clave";
      campo.parentNode.insertBefore(caja, campo);
      caja.appendChild(campo);
      caja.appendChild(boton);
    }
  });

  // ---------- Listas encadenadas: región -> provincia -> distrito ----------
  var urlUbigeo = document.body.getAttribute("data-url-ubigeo");

  function llenar(select, opciones, textoVacio) {
    select.innerHTML = "";
    var vacio = document.createElement("option");
    vacio.value = ""; vacio.textContent = textoVacio;
    select.appendChild(vacio);
    opciones.forEach(function (o) {
      var op = document.createElement("option");
      op.value = o[0]; op.textContent = o[1];
      select.appendChild(op);
    });
    select.disabled = opciones.length === 0;
  }

  function cargarOpciones(nivel, padre) {
    return fetch(urlUbigeo.replace("NIVEL", nivel) + "?padre=" + encodeURIComponent(padre))
      .then(function (r) { return r.json(); })
      .then(function (d) { return d.opciones; });
  }

  document.querySelectorAll("form").forEach(function (form) {
    var dep = form.querySelector("[data-ubigeo=departamento]");
    var prov = form.querySelector("[data-ubigeo=provincia]");
    var dist = form.querySelector("[data-ubigeo=distrito]");
    if (!dep || !prov || !dist) return;
    var esFiltro = form.hasAttribute("data-filtros");
    var vacioProv = prov.options.length ? prov.options[0].textContent : "";
    var vacioDist = dist.options.length ? dist.options[0].textContent : "";
    if (!dep.value) prov.disabled = true;
    if (!prov.value) dist.disabled = true;

    dep.addEventListener("change", function () {
      llenar(dist, [], vacioDist);
      if (!dep.value) { llenar(prov, [], vacioProv); form.dispatchEvent(new Event("filtrar")); return; }
      prov.disabled = true;
      cargarOpciones("provincias", dep.value).then(function (ops) {
        llenar(prov, ops, vacioProv);
        form.dispatchEvent(new Event("filtrar"));
      });
    });
    prov.addEventListener("change", function () {
      if (!prov.value) { llenar(dist, [], vacioDist); form.dispatchEvent(new Event("filtrar")); return; }
      dist.disabled = true;
      cargarOpciones("distritos", prov.value).then(function (ops) {
        llenar(dist, ops, vacioDist);
        form.dispatchEvent(new Event("filtrar"));
      });
    });
    if (!esFiltro) form.addEventListener("submit", function () {  // enviar aunque esté deshabilitado
      prov.disabled = false; dist.disabled = false;
    });
  });

  var abrirFiltros = document.querySelector("[data-abrir-filtros]");
  if (abrirFiltros) abrirFiltros.addEventListener("click", function () {
    var f = abrirFiltros.closest("form");
    var abierto = f.classList.toggle("abierto");
    abrirFiltros.setAttribute("aria-expanded", abierto ? "true" : "false");
  });

  // ---------- Publicar oferta: los requisitos se adaptan al tipo de puesto ----------
  var radiosNivel = document.querySelectorAll("input[name=nivel]");
  if (radiosNivel.length) {
    var marcar = function (campo, valor) {
      var c = document.querySelector("[data-requisito=" + campo + "]");
      if (c) c.checked = valor;
    };
    var aplicarNivel = function (nivel, inicial) {
      if (inicial) return;  // al editar, se respetan las casillas guardadas
      if (nivel === "profesional") { marcar("requiere_cv", true); }
      else { marcar("requiere_cv", false); marcar("requiere_titulo", false); marcar("requiere_certificados", false); }
    };
    radiosNivel.forEach(function (r) { r.addEventListener("change", function () { aplicarNivel(r.value); }); });
    // Si marca "Profesional" o "Técnico" en tipo de empleo, se sugiere el tipo de puesto profesional
    document.querySelectorAll("input[name=tipos_empleo]").forEach(function (c) {
      c.addEventListener("change", function () {
        if (c.checked && (c.value === "profesional" || c.value === "tecnico")) {
          var p = document.querySelector("input[name=nivel][value=profesional]");
          if (p && !p.checked) { p.checked = true; aplicarNivel("profesional"); }
        }
      });
    });
  }

  // ---------- Panel de trabajos: los resultados se actualizan solos ----------
  var filtros = document.querySelector("form[data-filtros]");
  var resultados = document.getElementById("resultados");
  if (filtros && resultados) {
    var ultimo = 0;
    var actualizar = function () {
      var params = new URLSearchParams();
      new FormData(filtros).forEach(function (v, k) { if (v) params.append(k, v); });
      var qs = params.toString();
      var peticion = ++ultimo;
      resultados.classList.add("cargando");
      fetch("?" + qs, { headers: { "X-Requested-With": "fetch" } })
        .then(function (r) { return r.text(); })
        .then(function (html) {
          if (peticion !== ultimo) return;  // llegó una respuesta más nueva
          resultados.innerHTML = html;
          resultados.classList.remove("cargando");
          history.replaceState(null, "", qs ? "?" + qs : location.pathname);
        })
        .catch(function () { filtros.submit(); });
    };
    filtros.addEventListener("filtrar", actualizar);

    // Cada 60 segundos se revisa si hay ofertas nuevas, sin que el usuario tenga que recargar
    setInterval(function () {
      if (document.hidden || document.activeElement && document.activeElement.form === filtros) return;
      var antes = resultados.querySelector(".contador");
      var params = new URLSearchParams();
      new FormData(filtros).forEach(function (v, k) { if (v) params.append(k, v); });
      fetch("?" + params.toString(), { headers: { "X-Requested-With": "fetch" } })
        .then(function (r) { return r.text(); })
        .then(function (html) {
          var tmp = document.createElement("div"); tmp.innerHTML = html;
          var despues = tmp.querySelector(".contador");
          if (!antes || !despues) return;
          var nuevas = parseInt(despues.dataset.total, 10) - parseInt(antes.dataset.total, 10);
          if (despues.dataset.primera !== antes.dataset.primera || nuevas !== 0) {
            resultados.innerHTML = html;
            if (nuevas > 0) avisar(nuevas === 1 ? "Se publicó 1 oferta nueva" : "Se publicaron " + nuevas + " ofertas nuevas");
          }
        }).catch(function () {});
    }, 60000);

    function avisar(texto) {
      var t = document.createElement("div");
      t.className = "toast"; t.setAttribute("role", "status"); t.textContent = texto;
      document.body.appendChild(t);
      setTimeout(function () { t.remove(); }, 5000);
    }
    filtros.querySelectorAll("select:not([data-ubigeo=departamento]):not([data-ubigeo=provincia])").forEach(function (s) {
      s.addEventListener("change", actualizar);
    });
    document.querySelectorAll("[form=" + filtros.id + "]").forEach(function (el) {
      el.addEventListener("change", actualizar);
    });
    var espera;
    var texto = filtros.querySelector("input[name=q]");
    if (texto) texto.addEventListener("input", function () { clearTimeout(espera); espera = setTimeout(actualizar, 400); });
    filtros.addEventListener("submit", function (e) { e.preventDefault(); actualizar(); });
    var limpiar = filtros.querySelector("[data-limpiar]");
    if (limpiar) limpiar.addEventListener("click", function (e) {
      e.preventDefault();
      filtros.querySelectorAll("select").forEach(function (s) { s.value = ""; });
      if (texto) texto.value = "";
      var p = filtros.querySelector("[data-ubigeo=provincia]"), d = filtros.querySelector("[data-ubigeo=distrito]");
      if (p) llenar(p, [], p.options[0] ? p.options[0].textContent : "");
      if (d) llenar(d, [], d.options[0] ? d.options[0].textContent : "");
      actualizar();
    });
  }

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


/* Identificación automática: al completar el DNI (8) o RUC (11) se consulta y se muestran los nombres. */
(function () {
  document.querySelectorAll("form.form-identificar").forEach(function (form) {
    var input = form.querySelector("[data-identificar]");
    var destino = document.querySelector(form.dataset.destino);
    var boton = form.querySelector(".boton-consultar");
    if (!input || !destino) return;
    var largos = input.dataset.identificar === "postulante" ? [8] : [8, 11];
    var ultimo = "", enCurso = null;

    function consultar() {
      var numero = input.value.replace(/\D/g, "");
      if (enCurso) enCurso.abort();
      enCurso = new AbortController();
      ultimo = numero;
      destino.innerHTML = '<div class="consultando">Consultando ' + (numero.length === 11 ? "SUNAT" : "RENIEC") + "…</div>";
      var datos = new FormData(form);
      datos.set(input.name, numero);
      datos.set("accion", "consultar");
      fetch(form.action, {method: "POST", body: datos, headers: {"X-Requested-With": "fetch"}, signal: enCurso.signal})
        .then(function (r) { return r.text(); })
        .then(function (html) {
          destino.innerHTML = html;
          var ok = destino.querySelector(".identificado");
          if (boton) boton.hidden = !!ok;
          var ingresar = destino.querySelector(".identificado button, .identificado .boton");
          if (ingresar && !destino.querySelector("input[name=acepto]")) ingresar.focus();
        })
        .catch(function (e) {
          if (e.name === "AbortError") return;
          destino.innerHTML = '<div class="errores-generales" role="alert">No hay conexión con el servidor. ' +
            '<button type="button" class="boton secundario chico" data-reintentar>Reintentar</button></div>';
        });
    }

    input.addEventListener("input", function () {
      var limpio = input.value.replace(/\D/g, "");
      if (limpio !== input.value) input.value = limpio;
      if (largos.indexOf(limpio.length) >= 0 && limpio !== ultimo) {
        consultar();
      } else if (largos.indexOf(limpio.length) < 0) {
        ultimo = "";
        destino.innerHTML = "";
        if (boton) boton.hidden = false;
      }
    });
    form.addEventListener("submit", function (ev) { ev.preventDefault(); consultar(); });
    destino.addEventListener("click", function (ev) {
      if (ev.target.closest("[data-reintentar]")) { ev.preventDefault(); consultar(); }
      if (ev.target.closest("[data-limpiar]")) {
        ev.preventDefault();
        input.value = ""; ultimo = ""; destino.innerHTML = "";
        if (boton) boton.hidden = false;
        input.focus();
      }
    });
  });

  /* Ingreso del empleador: muestra a qué cuenta corresponde el RUC/DNI; la contraseña se pide igual. */
  var formCuenta = document.querySelector("form[data-cuenta-url]");
  if (formCuenta) {
    var campo = formCuenta.querySelector("input[name=username]");
    var aviso = document.createElement("div");
    aviso.className = "cuenta-identificada";
    aviso.setAttribute("aria-live", "polite");
    campo.insertAdjacentElement("afterend", aviso);
    var anterior = "";
    campo.addEventListener("input", function () {
      var n = campo.value.trim();
      if (n === anterior) return;
      anterior = n;
      if (!/^\d{8}$|^\d{11}$/.test(n)) { aviso.textContent = ""; return; }
      fetch(formCuenta.dataset.cuentaUrl + "?numero=" + encodeURIComponent(n))
        .then(function (r) { return r.json(); })
        .then(function (d) {
          if (campo.value.trim() !== n) return;
          if (d.estado === "ok") {
            aviso.innerHTML = "";
            var b = document.createElement("b"); b.textContent = d.nombre;
            aviso.append("✓ Cuenta de ", b, d.fuente ? " (validada con " + d.fuente + ")" : "");
            aviso.className = "cuenta-identificada ok";
          } else if (d.estado === "sin_cuenta") {
            aviso.innerHTML = 'No hay una cuenta con este documento. <a href="' + d.registro + '">Crear cuenta</a>';
            aviso.className = "cuenta-identificada";
          } else { aviso.textContent = d.mensaje || ""; aviso.className = "cuenta-identificada"; }
        }).catch(function () { aviso.textContent = ""; });
    });
  }
})();


/* Panel del moderador: marcar todas las ofertas sin observaciones */
(function () {
  var todas = document.querySelector("[data-marcar-todas]");
  if (!todas) return;
  todas.addEventListener("change", function () {
    document.querySelectorAll("[data-aprobable]").forEach(function (c) { c.checked = todas.checked; });
  });
})();
