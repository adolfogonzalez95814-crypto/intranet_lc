# Implementation Plan: [FEATURE]

**Branch**: `[###-feature-name]` | **Date**: [DATE] | **Spec**: [link]

**Input**: Feature specification from `/specs/[###-feature-name]/spec.md`

**Note**: This template is filled in by the `/speckit.plan` command; its definition describes the execution workflow.

## Summary

[Extract from feature spec: primary requirement + technical approach from research]

## Technical Context

<!--
  Intranet LC: el stack es fijo (constitución art. III, docs/ARQUITECTURA.md §1–§3).
  NO reabrir estas decisiones ni marcarlas como NEEDS CLARIFICATION; solo completar lo propio de la feature.
-->

**Language/Version**: Python 3.13 · Django 5.2 LTS (fijo)
**Primary Dependencies**: Django, HTMX, Bootstrap 5.3 (fijo). Nuevas: [ninguna | lista con justificación → Complexity Tracking y aprobación del usuario]
**Storage**: MySQL 8.4 (fijo). Modelos nuevos o cambiados: [ninguno | lista → data-model.md]; archivos en `private_media/` [sí/no]
**Testing**: pytest-django; cliente de pruebas de Django; verificación visual con `ui-verifier` si hay interfaz (fijo)
**Target Platform**: Docker Compose en NAS (~4 GB RAM) + MySQL en Windows Server (fijo)
**Project Type**: Monolito web Django con plantillas en servidor (fijo)
**Apps afectadas**: [p. ej. `apps/employees`, `apps/core`]
**Permisos**: [códigos de `docs/PERMISOS.md` §3 que usa; nuevos → checklist §11.2]
**Rutas nuevas**: [URL · método · permiso · plantilla/parcial] (esta tabla sustituye a `contracts/`: no hay API)
**Constraints**: [solo los propios de la feature; si no hay, "Ninguna adicional"]

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

[Gates determined based on constitution file]

## Project Structure

### Documentation (this feature)

```text
specs/[###-feature]/
├── plan.md              # This file (/speckit.plan command output)
├── research.md          # Phase 0 output (/speckit.plan command)
├── data-model.md        # Phase 1 output (/speckit.plan command)
├── quickstart.md        # Phase 1 output (/speckit.plan command)
└── tasks.md             # Phase 2 output (/speckit.tasks command - NOT created by /speckit.plan)
```

### Source Code (repository root)

<!-- Estructura fija (docs/ARQUITECTURA.md §3–§4). Lista solo los archivos que esta feature crea o cambia. -->

```text
apps/[modulo]/
├── models.py  selectors.py  services.py  forms.py  views.py  urls.py  admin.py
├── templates/[modulo]/        # páginas y parciales _xxx.html
└── tests/
```

**Structure Decision**: [Document the selected structure and reference the real
directories captured above]

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| [e.g., 4th project] | [current need] | [why 3 projects insufficient] |
| [e.g., Repository pattern] | [specific problem] | [why direct DB access insufficient] |
