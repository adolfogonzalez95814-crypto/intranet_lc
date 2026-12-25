// Único JavaScript propio: el logo esconde o muestra la barra lateral y recuerda la elección,
// salvo en el teléfono, donde va encima del contenido y cada página empieza con ella cerrada.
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
