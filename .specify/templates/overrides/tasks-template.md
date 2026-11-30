---

description: "Task list template for feature implementation"
---

# Tasks: [FEATURE NAME]

**Input**: Design documents from `/specs/[###-feature-name]/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md (tabla "Rutas nuevas" del plan en lugar de contracts/)

**Tests**: OBLIGATORIOS (constitución art. II, TDD). Cada historia empieza con sus tests, que deben FALLAR antes de implementar. Tests funcionales con el cliente de pruebas de Django: estructura, textos, permisos (visible/oculto, 403) y parciales HTMX.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- Intranet LC (Django): `apps/<modulo>/{models,selectors,services,forms,views,urls,admin}.py`, `apps/<modulo>/templates/<modulo>/` (parciales `_xxx.html`), `apps/<modulo>/tests/test_<tema>.py` (ver `docs/ARQUITECTURA.md` §3–§4)

<!--
  ============================================================================
  IMPORTANT: The tasks below are SAMPLE TASKS for illustration purposes only.

  The /speckit.tasks command MUST replace these with actual tasks based on:
  - User stories from spec.md (with their priorities P1, P2, P3...)
  - Feature requirements from plan.md
  - Entities from data-model.md
  - Rutas nuevas (URL, permiso, plantilla) de la tabla del plan.md

  Tasks MUST be organized by user story so each story can be:
  - Implemented independently
  - Tested independently
  - Delivered as an MVP increment

  DO NOT keep these sample tasks in the generated tasks.md file.
  ============================================================================
-->

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [ ] T001 Create project structure per implementation plan
- [ ] T002 Initialize [language] project with [framework] dependencies
- [ ] T003 [P] Configure linting and formatting tools

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

Examples of foundational tasks (adjust based on your project):

- [ ] T004 Setup database schema and migrations framework
- [ ] T005 [P] Implement authentication/authorization framework
- [ ] T006 [P] Setup API routing and middleware structure
- [ ] T007 Create base models/entities that all stories depend on
- [ ] T008 Configure error handling and logging infrastructure
- [ ] T009 Setup environment configuration management

**Checkpoint**: Foundation ready - user story implementation can now begin in parallel

---

## Phase 3: User Story 1 - [Title] (Priority: P1) 🎯 MVP

**Goal**: [Brief description of what this story delivers]

**Independent Test**: [How to verify this story works on its own]

### Tests for User Story 1 (OBLIGATORIOS — se escriben primero) ⚠️

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [ ] T010 [P] [US1] Test de vista/permisos para [ruta] in apps/[modulo]/tests/test_[name].py
- [ ] T011 [P] [US1] Test de flujo para [recorrido del usuario] in apps/[modulo]/tests/test_[flujo].py

### Implementation for User Story 1

- [ ] T012 [P] [US1] Create [Entity1] model in apps/[modulo]/models.py  # [entity1].py
- [ ] T013 [P] [US1] Create [Entity2] model in apps/[modulo]/models.py  # [entity2].py
- [ ] T014 [US1] Implement [Service] in apps/[modulo]/services.py (depends on T012, T013)
- [ ] T015 [US1] Implement [endpoint/feature] in apps/[modulo]/views.py + templates/[modulo]/
- [ ] T016 [US1] Add validation and error handling
- [ ] T017 [US1] Add logging for user story 1 operations

- [ ] TXXX [US1] Verificación visual con `ui-verifier` contra la referencia visual de la spec; capturas en `specs/[###-feature-name]/capturas/` (omitir si la historia no tiene interfaz)

**Checkpoint**: At this point, User Story 1 should be fully functional and testable independently

---

## Phase 4: User Story 2 - [Title] (Priority: P2)

**Goal**: [Brief description of what this story delivers]

**Independent Test**: [How to verify this story works on its own]

### Tests for User Story 2 (OBLIGATORIOS — se escriben primero) ⚠️

- [ ] T018 [P] [US2] Test de vista/permisos para [ruta] in apps/[modulo]/tests/test_[name].py
- [ ] T019 [P] [US2] Test de flujo para [recorrido del usuario] in apps/[modulo]/tests/test_[flujo].py

### Implementation for User Story 2

- [ ] T020 [P] [US2] Create [Entity] model in apps/[modulo]/models.py  # [entity].py
- [ ] T021 [US2] Implement [Service] in apps/[modulo]/services.py
- [ ] T022 [US2] Implement [endpoint/feature] in apps/[modulo]/views.py + templates/[modulo]/
- [ ] T023 [US2] Integrate with User Story 1 components (if needed)

- [ ] TXXX [US2] Verificación visual con `ui-verifier` contra la referencia visual de la spec; capturas en `specs/[###-feature-name]/capturas/` (omitir si la historia no tiene interfaz)

**Checkpoint**: At this point, User Stories 1 AND 2 should both work independently

---

## Phase 5: User Story 3 - [Title] (Priority: P3)

**Goal**: [Brief description of what this story delivers]

**Independent Test**: [How to verify this story works on its own]

### Tests for User Story 3 (OBLIGATORIOS — se escriben primero) ⚠️

- [ ] T024 [P] [US3] Test de vista/permisos para [ruta] in apps/[modulo]/tests/test_[name].py
- [ ] T025 [P] [US3] Test de flujo para [recorrido del usuario] in apps/[modulo]/tests/test_[flujo].py

### Implementation for User Story 3

- [ ] T026 [P] [US3] Create [Entity] model in apps/[modulo]/models.py  # [entity].py
- [ ] T027 [US3] Implement [Service] in apps/[modulo]/services.py
- [ ] T028 [US3] Implement [endpoint/feature] in apps/[modulo]/views.py + templates/[modulo]/

- [ ] TXXX [US3] Verificación visual con `ui-verifier` contra la referencia visual de la spec; capturas en `specs/[###-feature-name]/capturas/` (omitir si la historia no tiene interfaz)

**Checkpoint**: All user stories should now be independently functional

---

[Add more user story phases as needed, following the same pattern]

---

## Phase N: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [ ] TXXX [P] Documentation updates in docs/
- [ ] TXXX Code cleanup and refactoring
- [ ] TXXX Performance optimization across all stories
- [ ] TXXX Cobertura: `apps/authz` 100 %, resto ≥ 80 % (`uv run pytest -q --cov`)
- [ ] TXXX Security hardening
- [ ] TXXX Run quickstart.md validation

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies - can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion - BLOCKS all user stories
- **User Stories (Phase 3+)**: All depend on Foundational phase completion
  - User stories can then proceed in parallel (if staffed)
  - Or sequentially in priority order (P1 → P2 → P3)
- **Polish (Final Phase)**: Depends on all desired user stories being complete

### User Story Dependencies

- **User Story 1 (P1)**: Can start after Foundational (Phase 2) - No dependencies on other stories
- **User Story 2 (P2)**: Can start after Foundational (Phase 2) - May integrate with US1 but should be independently testable
- **User Story 3 (P3)**: Can start after Foundational (Phase 2) - May integrate with US1/US2 but should be independently testable

### Within Each User Story

- Tests MUST be written and FAIL before implementation
- Models before services
- Services before endpoints
- Core implementation before integration
- Story complete before moving to next priority

### Parallel Opportunities

- All Setup tasks marked [P] can run in parallel
- All Foundational tasks marked [P] can run in parallel (within Phase 2)
- Once Foundational phase completes, all user stories can start in parallel (if team capacity allows)
- All tests for a user story marked [P] can run in parallel
- Models within a story marked [P] can run in parallel
- Different user stories can be worked on in parallel by different team members

---

## Parallel Example: User Story 1

```bash
# Launch all tests for User Story 1 together:
Task: "Test de vista/permisos para [ruta] in apps/[modulo]/tests/test_[name].py"
Task: "Test de flujo para [recorrido del usuario] in apps/[modulo]/tests/test_[flujo].py"

# Launch all models for User Story 1 together:
Task: "Create [Entity1] model in apps/[modulo]/models.py  # [entity1].py"
Task: "Create [Entity2] model in apps/[modulo]/models.py  # [entity2].py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL - blocks all stories)
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: Test User Story 1 independently
5. Deploy/demo if ready

### Incremental Delivery

1. Complete Setup + Foundational → Foundation ready
2. Add User Story 1 → Test independently → Deploy/Demo (MVP!)
3. Add User Story 2 → Test independently → Deploy/Demo
4. Add User Story 3 → Test independently → Deploy/Demo
5. Each story adds value without breaking previous stories

### Parallel Team Strategy

With multiple developers:

1. Team completes Setup + Foundational together
2. Once Foundational is done:
   - Developer A: User Story 1
   - Developer B: User Story 2
   - Developer C: User Story 3
3. Stories complete and integrate independently

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Each user story should be independently completable and testable
- Verify tests fail before implementing
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
- Avoid: vague tasks, same file conflicts, cross-story dependencies that break independence
