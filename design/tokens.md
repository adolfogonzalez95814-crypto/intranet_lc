# Tokens de diseño — Intranet LC

> Fuente: sistema **Enterprise Governance** (`design/sistema-diseno.md`), elegido el 2026-11-30.
> Estos valores se pasan tal cual a `static/css/tokens.css` en la spec 001. Fuera de `tokens.css` y `themes/` no se escriben colores ni fuentes fijos.

## Colores

| Variable CSS | Valor | Uso |
|---|---|---|
| `--color-primary` | `#05174f` | Botones principales, barra superior, ítem activo de la barra lateral |
| `--color-primary-hover` | `#020c2e` | Hover / presionado de lo primario |
| `--color-primary-soft` | `#e8ecf8` | Fondos de etiquetas (chips), filas activas, fondos de filtros |
| `--color-secondary` | `#1b357d` | Controles secundarios, etiquetas de metadatos |
| `--color-link` | `#2563eb` | Enlaces y acciones dentro de tarjetas ("Ver expediente") |
| `--color-bg` | `#f8fafc` | Fondo general de la página |
| `--color-surface` | `#ffffff` | Tarjetas, modales, tablas |
| `--color-border` | `#e2e8f0` | Bordes y divisores |
| `--color-text` | `#0f172a` | Texto principal, etiquetas de formulario, títulos |
| `--color-text-muted` | `#64748b` | Texto secundario, ayudas, íconos deshabilitados |
| `--color-success` / `-soft` | `#0f766e` / `#f0fdfa` | Estados correctos |
| `--color-warning` / `-soft` | `#b45309` / `#fffbeb` | Avisos |
| `--color-danger` / `-soft` | `#b91c1c` / `#fef2f2` | Errores de validación, "Cerrar sesión", acciones destructivas |
| `--color-info` / `-soft` | `#1d4ed8` / `#eff6ff` | Mensajes informativos |

## Tipografía

| Variable CSS | Valor |
|---|---|
| `--font-base` | `"Inter", system-ui, sans-serif` |
| Pesos usados | 400, 500, 600, 700 |
| Títulos | semibold/bold con `letter-spacing: -0.02em … -0.01em` |
| Cuerpo | 14 px / 20 px (`body-md`); etiquetas 12 px (`label-md`) |
| Números (IDs, fechas) | `font-feature-settings: "tnum" 1` |

**Inter se sirve desde `static/fonts/` (archivos `.woff2` locales).** Los bocetos la cargan de Google Fonts, pero la intranet no sale a internet.

## Íconos

Los bocetos usan **Material Symbols Outlined**. Se sirve como fuente local en `static/fonts/` (no desde Google). Es un archivo estático, no una dependencia de Python.

## Forma y espacio

| Variable CSS | Valor | Uso |
|---|---|---|
| `--radius-sm` | `0.25rem` | Chips pequeños |
| `--radius` | `0.5rem` | Inputs, botones |
| `--radius-md` | `0.75rem` | Tarjetas |
| `--radius-lg` | `1rem` | Modales, tarjeta de login |
| `--radius-full` | `9999px` | Avatares, etiquetas tipo píldora |
| `--space-xs/sm/md/lg/xl` | `0.25 / 0.5 / 1 / 1.5 / 2 rem` | Ritmo de 4 px |
| `--sidebar-width` | `256px` | Barra lateral fija en escritorio |
| `--content-max` | `1600px` | Ancho máximo del contenido |
| `--shadow-sm` | `0 1px 2px rgb(0 0 0 / 5%)` | Campos y página actual (spec 005) |
| `--shadow` | `0 2px 12px rgb(15 23 42 / 4%)` | Franjas: filtros, paginación, lista vacía (spec 005) |
| `--shadow-md` | `0 4px 20px -2px rgb(0 0 0 / 5%)` | Tarjetas y pestaña activa (spec 005) |
| `--shadow-lg` | `0 20px 50px rgb(5 23 79 / 22%)` | Ventanas (spec 005) |

## Imagen de marca (los temas las sobrescriben)

| Variable CSS | Valor por defecto | Uso |
|---|---|---|
| `--bg-image` | `none` | Fondo de la página (un tema de temporada puede poner una imagen) |
| `--logo` | `url("../img/logo.svg")` | Logo de la barra superior y del login |

## Layout base (spec 001, `base.html`)

Tomado de los bocetos de empleados:
- **Barra superior** azul marino (`--color-primary`), de 64 px de alto, que empieza en el borde derecho de la barra lateral; a la izquierda, el logo en un cuadro redondeado y el nombre de la empresa.
- **Barra lateral** de 256 px y alto completo, fondo blanco: bloque superior con degradado azul marino, avatar circular de 64 px, nombre y rol; lista de módulos (ícono de 20 px + texto) con el activo como píldora azul marino y texto blanco; "Cerrar sesión" abajo en `--color-danger`.
- **Contenido** sobre `--color-bg`, con tarjetas blancas.
- **Clic en el logo** esconde o muestra la barra lateral, en cualquier tamaño de pantalla (comportamiento propio, no está en el boceto); al esconderla, la barra superior y el contenido ocupan todo el ancho. Entra y sale con una transición de 180 ms. En el teléfono (menos de 768 px) va encima del contenido, con el resto oscurecido, y se cierra también tocando fuera.
- Las medidas exactas no se copian aquí: se miden del `.html` del boceto (ver `design/mockups/README.md`).
