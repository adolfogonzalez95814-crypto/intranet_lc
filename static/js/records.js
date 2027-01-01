// Expediente (spec 007): zoom de las imágenes y, en pantallas angostas, ir al visor al elegir.
(function () {
  // La barra llega escondida: sin JavaScript no haría nada.
  function reveal(root) {
    var toolbar = root.querySelector('[data-ui="viewer-toolbar"]');
    if (toolbar) {
      toolbar.hidden = false;
      setZoom(toolbar, 100);
    }
  }

  // 100 % es la imagen ajustada al área (lo hace el CSS); los demás se miden contra ese tamaño.
  function setZoom(toolbar, level) {
    var image = toolbar.parentElement.querySelector('[data-ui="viewer-content"] img');
    image.style.width = image.style.height = "";
    if (level !== 100) {
      // La caja toma la forma de la imagen: si no, al acercar quedarían márgenes vacíos.
      var fit = Math.min(
        image.clientWidth / image.naturalWidth,
        image.clientHeight / image.naturalHeight
      );
      image.style.width = (image.naturalWidth * fit * level) / 100 + "px";
      image.style.height = (image.naturalHeight * fit * level) / 100 + "px";
    }
    toolbar.dataset.level = level;
    toolbar.querySelector("output").textContent = level + "%";
    toolbar.querySelectorAll("button[data-zoom]").forEach(function (button) {
      var next = level + Number(button.dataset.zoom);
      button.disabled = next < 50 || next > 200;
    });
  }

  // Delegados en `document`: el visor se reemplaza con HTMX.
  document.addEventListener("click", function (event) {
    var button = event.target.closest("button[data-zoom]");
    if (!button) return;
    var toolbar = button.closest('[data-ui="viewer-toolbar"]');
    setZoom(toolbar, Number(toolbar.dataset.level) + Number(button.dataset.zoom));
    // En un límite el botón se apaga y perdería el foco: pasa al otro.
    if (button.disabled) toolbar.querySelector("button[data-zoom]:not(:disabled)").focus();
  });

  // Si se pulsa antes de que llegue la imagen no hay con qué medir: se aplica al llegar.
  // `load` no sube por el documento, por eso se escucha al bajar.
  document.addEventListener(
    "load",
    function (event) {
      if (!event.target.matches || !event.target.matches(".viewer__image")) return;
      var toolbar = document.querySelector('[data-ui="viewer-toolbar"]');
      if (toolbar && toolbar.dataset.level) setZoom(toolbar, Number(toolbar.dataset.level));
    },
    true
  );

  document.addEventListener("htmx:load", function (event) {
    var shown = event.detail.elt;
    if (shown.id !== "viewer-document") return;
    reveal(shown);
    // Apilado, el visor queda debajo de la lista y no se vería que cambió.
    if (window.matchMedia("(max-width: 991.98px)").matches) {
      shown.parentElement.scrollIntoView({ block: "start" });
    }
  });

  reveal(document);
})();
