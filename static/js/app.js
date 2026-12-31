// Único JavaScript propio: la barra lateral, el ojo de la contraseña y la ventana común.

// El logo esconde o muestra la barra lateral y recuerda la elección, salvo en el teléfono, donde
// va encima del contenido y cada página empieza con ella cerrada.
(function () {
  var button = document.querySelector('[data-ui="logo"]');
  if (!button || !document.querySelector('[data-ui="sidebar"]')) return;
  var root = document.documentElement;
  var phone = window.matchMedia("(max-width: 767.98px)");

  function isOpen() {
    return root.getAttribute("data-sidebar") === "open";
  }
  function sync() {
    button.setAttribute("aria-expanded", isOpen() ? "true" : "false");
  }

  button.addEventListener("click", function () {
    var next = isOpen() ? "closed" : "open";
    root.setAttribute("data-sidebar", next);
    if (!phone.matches) {
      try {
        window.localStorage.setItem("sidebar", next);
      } catch (e) {}
    }
    sync();
  });
  sync();
})();

// Pantalla de acceso: el botón del ojo muestra u oculta la contraseña.
(function () {
  var toggle = document.querySelector('[data-ui="password-toggle"]');
  var input = document.querySelector('[data-ui="password-input"]');
  if (!toggle || !input) return;
  var icon = toggle.querySelector(".material-symbols-outlined");

  toggle.addEventListener("click", function () {
    var show = input.type === "password";
    input.type = show ? "text" : "password";
    toggle.setAttribute("aria-pressed", show ? "true" : "false");
    toggle.setAttribute("aria-label", show ? "Ocultar contraseña" : "Mostrar contraseña");
    if (icon) icon.textContent = show ? "visibility_off" : "visibility";
  });
})();

// Ventana común (#modal): se abre al llegar su contenido, se cierra con el evento `modal-close`
// que manda el servidor al guardar, y devuelve el foco a quien la abrió.
(function () {
  var element = document.getElementById("modal");
  if (!element) return;
  var content = document.getElementById("modal-content");
  var modal = bootstrap.Modal.getOrCreateInstance(element);
  var openerId = null;
  // Bootstrap ignora `hide()` mientras la ventana se abre: quien confirma muy rápido la vería
  // quedarse abierta con lo que ya se guardó. En ese caso se cierra al terminar de abrirse.
  var opening = false;
  var closeWhenShown = false;
  var contentAt = 0;
  var closed = null;

  function focusField() {
    var field = content.querySelector('[aria-invalid="true"], .error-card a') ||
      content.querySelector("[autofocus]");
    if (field) field.focus();
  }

  // `afterSettle` y no `afterSwap`: htmx enfoca antes el `autofocus`, y con errores el foco debe
  // quedar en el primer campo que falla.
  content.addEventListener("htmx:afterSettle", function (event) {
    if (event.detail.target !== content || !content.children.length) return;
    contentAt = event.timeStamp;
    var source = event.detail.requestConfig.elt;
    // Con errores, quien pidió es el formulario ya reemplazado: no es quien abrió la ventana.
    if (source.isConnected && !content.contains(source)) {
      // Una opción de menú deja de verse al pulsarla: el foco vuelve al botón que abrió el menú.
      var menu = source.closest(".dropdown-menu");
      openerId = menu ? menu.getAttribute("aria-labelledby") : source.id;
    }
    if (content.inert) return; // se está cerrando: lo que haya llegado se abre al terminar
    if (element.classList.contains("show")) focusField();
    else {
      opening = true;
      modal.show();
    }
  });
  function close() {
    if (opening) closeWhenShown = true;
    else modal.hide();
  }
  // Con `data-keep-open` (algo que solo se muestra una vez) la ventana no se cierra, ni con Escape,
  // hasta que se pulsa su botón `data-modal-done`.
  element.addEventListener("hide.bs.modal", function (event) {
    if (content.querySelector("[data-keep-open]")) event.preventDefault();
    else {
      // Mientras se cierra, el formulario sigue a la vista: otro clic lo enviaría de nuevo.
      content.inert = true;
      closed = content.firstElementChild;
    }
  });
  // Una respuesta que venía en camino (otra opción pulsada antes) no debe taparlo.
  content.addEventListener("htmx:beforeSwap", function (event) {
    if (content.querySelector("[data-keep-open]")) event.detail.shouldSwap = false;
  });
  content.addEventListener("click", function (event) {
    if (!event.target.closest("[data-modal-done]")) return;
    // "Listo" aparece donde estaba el botón que guardó: el segundo clic de un doble clic, o Enter
    // sostenido, lo pulsaría antes de que nadie leyera la contraseña.
    if (event.timeStamp - contentAt < 1000) return;
    var kept = content.querySelector("[data-keep-open]");
    if (kept) kept.removeAttribute("data-keep-open");
    close();
  });
  element.addEventListener("shown.bs.modal", function () {
    opening = false;
    if (closeWhenShown) modal.hide();
    else focusField();
    closeWhenShown = false;
  });
  element.addEventListener("hidden.bs.modal", function () {
    content.inert = false;
    // Mientras se cerraba llegó otro contenido; una contraseña se perdería sin que nadie la viera.
    if (content.firstElementChild !== closed) {
      opening = true;
      modal.show();
      return;
    }
    content.replaceChildren();
    // Por su `id`: al guardar, la lista se redibuja y el botón puede ser otro.
    var opener = openerId && document.getElementById(openerId);
    if (opener) opener.focus();
    openerId = null;
  });
  document.body.addEventListener("modal-close", function (event) {
    // Si se cerró a mano con el guardado en camino, el formulario ya no está y htmx avisa desde
    // `body`: esa respuesta no debe cerrar otra ventana que se haya abierto después.
    if (!content.contains(event.target)) return;
    close();
  });
})();
