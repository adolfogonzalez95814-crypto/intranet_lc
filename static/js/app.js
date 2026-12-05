// Único JavaScript propio: el logo esconde o muestra la barra lateral y recuerda la elección.
(function () {
  var button = document.querySelector('[data-ui="logo"]');
  var sidebar = document.querySelector('[data-ui="sidebar"]');
  if (!button || !sidebar) return;
  var root = document.documentElement;

  function isOpen() {
    return window.getComputedStyle(sidebar).display !== "none";
  }
  function sync() {
    button.setAttribute("aria-expanded", isOpen() ? "true" : "false");
  }

  button.addEventListener("click", function () {
    var next = isOpen() ? "closed" : "open";
    root.setAttribute("data-sidebar", next);
    try {
      window.localStorage.setItem("sidebar", next);
    } catch (e) {}
    sync();
  });
  sync();
})();
