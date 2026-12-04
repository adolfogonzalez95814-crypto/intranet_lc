# Feature Specification: [FEATURE NAME]

**Feature Branch**: `[###-feature-name]`

**Created**: [DATE]

**Status**: Draft

**Input**: User description: "$ARGUMENTS"

## User Scenarios & Testing *(mandatory)*

<!--
  IMPORTANT: User stories should be PRIORITIZED as user journeys ordered by importance.
  Each user story/journey must be INDEPENDENTLY TESTABLE - meaning if you implement just ONE of them,
  you should still have a viable MVP (Minimum Viable Product) that delivers value.

  Assign priorities (P1, P2, P3, etc.) to each story, where P1 is the most critical.
  Think of each story as a standalone slice of functionality that can be:
  - Developed independently
  - Tested independently
  - Deployed independently
  - Demonstrated to users independently
-->

### User Story 1 - [Brief Title] (Priority: P1)

[Describe this user journey in plain language]

**Why this priority**: [Explain the value and why it has this priority level]

**Independent Test**: [Describe how this can be tested independently - e.g., "Can be fully tested by [specific action] and delivers [specific value]"]

**Acceptance Scenarios**:

1. **Given** [initial state], **When** [action], **Then** [expected outcome]
2. **Given** [initial state], **When** [action], **Then** [expected outcome]

---

### User Story 2 - [Brief Title] (Priority: P2)

[Describe this user journey in plain language]

**Why this priority**: [Explain the value and why it has this priority level]

**Independent Test**: [Describe how this can be tested independently]

**Acceptance Scenarios**:

1. **Given** [initial state], **When** [action], **Then** [expected outcome]

---

### User Story 3 - [Brief Title] (Priority: P3)

[Describe this user journey in plain language]

**Why this priority**: [Explain the value and why it has this priority level]

**Independent Test**: [Describe how this can be tested independently]

**Acceptance Scenarios**:

1. **Given** [initial state], **When** [action], **Then** [expected outcome]

---

[Add more user stories as needed, each with an assigned priority]

### Edge Cases

<!--
  ACTION REQUIRED: The content in this section represents placeholders.
  Fill them out with the right edge cases.
-->

- What happens when [boundary condition]?
- How does system handle [error scenario]?

## Requirements *(mandatory)*

<!--
  ACTION REQUIRED: The content in this section represents placeholders.
  Fill them out with the right functional requirements.
-->

### Functional Requirements

- **FR-001**: System MUST [specific capability, e.g., "allow users to create accounts"]
- **FR-002**: System MUST [specific capability, e.g., "validate email addresses"]
- **FR-003**: Users MUST be able to [key interaction, e.g., "reset their password"]
- **FR-004**: System MUST [data requirement, e.g., "persist user preferences"]
- **FR-005**: System MUST [behavior, e.g., "log all security events"]

*Example of marking unclear requirements:*

- **FR-006**: System MUST authenticate users via [NEEDS CLARIFICATION: auth method not specified - email/password, SSO, OAuth?]
- **FR-007**: System MUST retain user data for [NEEDS CLARIFICATION: retention period not specified]

### Key Entities *(include if feature involves data)*

- **[Entity 1]**: [What it represents, key attributes without implementation]
- **[Entity 2]**: [What it represents, relationships to other entities]

## Success Criteria *(mandatory)*

<!--
  ACTION REQUIRED: Define measurable success criteria.
  These must be technology-agnostic and measurable.
-->

### Measurable Outcomes

- **SC-001**: [Measurable metric, e.g., "Users can complete account creation in under 2 minutes"]
- **SC-002**: [Measurable metric, e.g., "System handles 1000 concurrent users without degradation"]
- **SC-003**: [User satisfaction metric, e.g., "90% of users successfully complete primary task on first attempt"]
- **SC-004**: [Business metric, e.g., "Reduce support tickets related to [X] by 50%"]

## Interfaz *(obligatoria: si la spec no tiene pantallas, escribir solo "Sin interfaz")*

<!--
  Intranet LC — ver docs/ARQUITECTURA.md §9.4 y design/mockups/README.md.
  Toda pantalla tiene una referencia visual: un boceto o, si no hay, una pantalla ya aprobada.
-->

**Referencia visual**: una de las dos
- Boceto: `design/mockups/[###-feature-name]/[pantalla].png` (con su sección en `design/mockups/README.md`), **o**
- Sin boceto: se construye con `design/tokens.md`, el layout base y el patrón de una pantalla aprobada → indicar cuál y su captura de referencia: `specs/[###-otra-spec]/capturas/[pantalla].png`

**Mapa de elementos**: tabla en la sección de esta spec en `design/mockups/README.md` (selector en la referencia ↔ `[data-ui="…"]` en la intranet). Sin boceto, los selectores de la referencia son los `data-ui` de la pantalla aprobada.

**Criterios visuales** (5–10, verificables; `ui-verifier` mide los elementos del mapa y revisa estos criterios al cerrar cada historia):
1. [Posición/estructura, p. ej. "listado en tarjetas de 4 columnas con filtros arriba, como el directorio de 005"]
2. [Jerarquía y textos, p. ej. "título 'X' con contador; botón primario '+ Nuevo X' a la derecha, solo con permiso Y"]
3. [Colores por token, p. ej. "botón primario `--color-primary`; errores `--color-danger`"]
4. [Estados, p. ej. "modal abierto; error de validación en línea bajo el campo; lista vacía"]

## Permisos *(obligatoria si la spec muestra o modifica datos)*

- Permisos que usa (códigos de `docs/PERMISOS.md` §3): [p. ej. `employees.view`]
- Permisos o recursos nuevos: [ninguno | lista] → si hay, seguir el checklist de `docs/PERMISOS.md` §11.2 (catálogo, matriz, tests §12) dentro de esta spec

## Assumptions

<!--
  ACTION REQUIRED: The content in this section represents placeholders.
  Fill them out with the right assumptions based on reasonable defaults
  chosen when the feature description did not specify certain details.
-->

- [Assumption about target users, e.g., "Users have stable internet connectivity"]
- [Assumption about scope boundaries, e.g., "Mobile support is out of scope for v1"]
- [Assumption about data/environment, e.g., "Existing authentication system will be reused"]
- [Dependency on existing system/service, e.g., "Requires access to the existing user profile API"]
