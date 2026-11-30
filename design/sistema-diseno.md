---
name: Enterprise Governance
colors:
  surface: '#f8f9ff'
  surface-dim: '#cbdbf5'
  surface-bright: '#f8f9ff'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#eff4ff'
  surface-container: '#e5eeff'
  surface-container-high: '#dce9ff'
  surface-container-highest: '#d3e4fe'
  on-surface: '#0b1c30'
  on-surface-variant: '#454650'
  inverse-surface: '#213145'
  inverse-on-surface: '#eaf1ff'
  outline: '#767681'
  outline-variant: '#c6c5d1'
  surface-tint: '#4d5b95'
  primary: '#000110'
  on-primary: '#ffffff'
  primary-container: '#05174f'
  on-primary-container: '#7482be'
  inverse-primary: '#b7c4ff'
  secondary: '#435aa4'
  on-secondary: '#ffffff'
  secondary-container: '#9ab0ff'
  on-secondary-container: '#284189'
  tertiary: '#00020d'
  on-tertiary: '#ffffff'
  tertiary-container: '#00184d'
  on-tertiary-container: '#4a7dff'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#dde1ff'
  primary-fixed-dim: '#b7c4ff'
  on-primary-fixed: '#04164e'
  on-primary-fixed-variant: '#35437b'
  secondary-fixed: '#dce1ff'
  secondary-fixed-dim: '#b5c4ff'
  on-secondary-fixed: '#00164e'
  on-secondary-fixed-variant: '#2a428a'
  tertiary-fixed: '#dbe1ff'
  tertiary-fixed-dim: '#b4c5ff'
  on-tertiary-fixed: '#00174b'
  on-tertiary-fixed-variant: '#003ea8'
  background: '#f8f9ff'
  on-background: '#0b1c30'
  surface-variant: '#d3e4fe'
typography:
  headline-xl:
    fontFamily: Inter
    fontSize: 36px
    fontWeight: '700'
    lineHeight: 44px
    letterSpacing: -0.02em
  headline-xl-mobile:
    fontFamily: Inter
    fontSize: 28px
    fontWeight: '700'
    lineHeight: 36px
    letterSpacing: -0.01em
  headline-lg:
    fontFamily: Inter
    fontSize: 28px
    fontWeight: '600'
    lineHeight: 36px
    letterSpacing: -0.02em
  headline-lg-mobile:
    fontFamily: Inter
    fontSize: 22px
    fontWeight: '600'
    lineHeight: 30px
    letterSpacing: -0.01em
  headline-md:
    fontFamily: Inter
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 28px
    letterSpacing: -0.01em
  headline-sm:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '600'
    lineHeight: 24px
    letterSpacing: -0.005em
  body-lg:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
    letterSpacing: 0em
  body-md:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
    letterSpacing: 0em
  body-sm:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '400'
    lineHeight: 16px
    letterSpacing: 0.005em
  label-lg:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '600'
    lineHeight: 20px
    letterSpacing: 0.01em
  label-md:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '600'
    lineHeight: 16px
    letterSpacing: 0.02em
  label-sm:
    fontFamily: Inter
    fontSize: 11px
    fontWeight: '500'
    lineHeight: 14px
    letterSpacing: 0.04em
  tabular-data:
    fontFamily: Inter
    fontSize: 13px
    fontWeight: '400'
    lineHeight: 18px
    letterSpacing: 0em
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  gutter: 1.5rem
  gutter-sm: 1rem
  margin: 2rem
  margin-sm: 1rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 1rem
  space-lg: 1.5rem
  space-xl: 2rem
---

## Brand & Style

This design system establishes an authoritative, reliable, and friction-free interface tailored for enterprise workforce management, global HR operations, and user access governance. The design aesthetic is grounded in **Corporate / Modern**, prioritizing information density, scannability, and institutional credibility over decorative excess.

### Personality & Emotional Tenor
- **Authoritative & Institutional:** Commands trust during high-stakes administrative tasks, audits, and compliance workflows.
- **Precise & Systematic:** Clean alignments, deterministic data hierarchy, and calm surface treatments eliminate cognitive strain.
- **Unobtrusive & Functional:** The UI steps back, elevating workforce metrics, identity registries, and organizational charts.

### Visual Grammar
- **Base Style:** Structured corporate modernism using low-contrast surface divisions, crisp neutral borders, and measured indigo-navy focal points.
- **Color Restraint:** Vibrant accents are reserved strictly for interactive affordances and critical status indicators; chrome remains anchored in crisp slates and stark white containers.

## Colors

The palette leverages a deep navy core with structured slate-blue secondary accents and high-clarity neutrals to ensure WCAG AAA/AA compliance across dense enterprise workflows.

### Roles & Tokens
- **Primary (`#05174f`):** Command actions, active primary navigation items, authoritative banners, and top-level brand markers.
- **Primary Hover / Dark (`#020c2e`):** State transitions for primary interactive nodes and pressed states.
- **Primary Container / Light (`#e8ecf8`):** Subtle active row highlights, soft pill badges, and contextual filter backdrops.
- **On Primary Container (`#05174f`):** High-contrast text and icons inside tinted containers.
- **Secondary / Accent (`#1b357d`):** Secondary controls, metadata tags, focused sub-navigation, and audit trail markers.
- **Tertiary / Action Blue (`#2563eb`):** In-grid functional links, active toggles, and direct workflow triggers.
- **Surface Canvas (`#f8fafc`):** The foundational viewport background, delivering gentle contrast against white content containers.
- **Surface Container (`#ffffff`):** Data tables, cards, modal sheets, and slide-overs.
- **Border / Divider (`#e2e8f0`):** Structural boundaries, column dividers, and low-contrast perimeter lines.
- **Text Primary (`#0f172a`):** Primary tabular data, form labels, and section headings.
- **Text Secondary (`#64748b`):** Column metadata, supporting timestamps, helper hints, and disabled iconography.

### Status Tones
- **Success:** `#0f766e` (Container: `#f0fdfa`, Text: `#115e59`)
- **Warning:** `#b45309` (Container: `#fffbeb`, Text: `#92400e`)
- **Critical / Danger:** `#b91c1c` (Container: `#fef2f2`, Text: `#991b1b`)
- **Info / Status Blue:** `#1d4ed8` (Container: `#eff6ff`, Text: `#1e40af`)

## Typography

The typographic system is built entirely on `Inter`, leveraging its technical neutral grotesque clarity, tall x-height, and open counters to handle complex enterprise spreadsheets, user directories, and multi-tenant permission matrices.

### Rules & Formatting
- **Tabular Figures:** Always apply `font-feature-settings: "tnum" 1` to numeric columns, monetary compensation displays, and employee ID matrices to ensure precise visual alignment.
- **Hierarchy Distinction:** Headings reserve semibold and bold weights with subtle negative tracking (`-0.02em` to `-0.01em`) to maintain crisp optical weight without crowding data cards.
- **Form & Input Hierarchy:** Form fields use `label-md` for static labels and `body-md` for interactive inputs, keeping vertical line heights strictly predictable at 20px intervals.

## Layout & Spacing

The layout model utilizes a fluid 12-column system pinned to a maximum content width of `1600px` for ultra-wide administrative dashboards, scaling down to persistent fluid containers across responsive breakpoints.

### Breakpoints & Layout Matrix
- **Desktop (>= 1280px):** 12 columns, `margin: 2rem`, `gutter: 1.5rem`. Accommodates persistent left rail navigation (fixed `256px` or compact `72px`), breadcrumb bars, and dual-column administrative review flows.
- **Tablet (768px - 1279px):** 8 columns, `margin: 1.5rem`, `gutter: 1rem`. Side navigation collapses into an overlay drawer; complex data tables expose horizontal scroll with pinned sticky user columns.
- **Mobile (< 768px):** 4 columns, `margin: 1rem`, `gutter: 1rem`. Multi-step HR approvals reflow to stacked single-column layouts; metric cards snap to swipeable or 2x2 grids.

### Density & Spacing Rhythm
Vertical rhythms operate strictly on multiples of `4px` (`0.25rem` = `space-xs`, `0.5rem` = `space-sm`, `1rem` = `space-md`). Enterprise density modes adjust card padding from `space-lg` (standard mode) to `space-md` (compact operational view for high-throughput HR admins).

## Elevation & Depth

This system avoids expressive skeuomorphism or heavy atmospheric blurs. Depth is communicated cleanly through **tonal surface separation** backed by razor-sharp, low-contrast structural outlines and subtle ambient drops.

### Elevation Hierarchy
- **Level 0 (Flat Canvas):** `#f8fafc`. Baseline backdrop for all page views.
- **Level 1 (Card & Content Blocks):** `#ffffff` background with a crisp border: `1px solid #e2e8f0`. Shadow: `0 1px 2px 0 rgba(15, 23, 42, 0.04)`.
- **Level 2 (Popovers, Select Menus, Dropdowns):** `#ffffff` background, `1px solid #cbd5e1`, with shadow: `0 4px 6px -1px rgba(15, 23, 42, 0.07), 0 2px 4px -2px rgba(15, 23, 42, 0.05)`.
- **Level 3 (Modals & Administrative Slide-Overs):** `#ffffff` container, `1px solid #cbd5e1`, paired with a darkened backdrop (`#0f172a` at 40% opacity). Shadow: `0 20px 25px -5px rgba(15, 23, 42, 0.1), 0 8px 10px -6px rgba(15, 23, 42, 0.06)`.

## Shapes

The design system adopts a calibrated **8px (`0.5rem`)** base corner radius (`roundedness: 2`). This balanced curvature delivers a modern, approachable feel without compromising the compact efficiency demanded by enterprise tables, modular inputs, and data dashboards.

### Corner Radius Mapping
- **Buttons, Inputs, Checkboxes, Selects:** `0.5rem` (8px).
- **Cards, Panels, Modal Windows:** `rounded-lg` at `1rem` (16px).
- **Pills, Status Tags, Avatar Badges:** Full pill (`9999px`) to visually differentiate metadata flags from actionable square-cornered elements.

## Components

### Buttons
- **Primary:** Background `#05174f`, text `#ffffff`, border `none`, radius `8px`. Hover: `#020c2e`. Focus: keyboard ring `2px solid #2563eb` with `2px` offset.
- **Secondary:** Background `#ffffff`, text `#1b357d`, border `1px solid #e2e8f0`. Hover: `#f8fafc` with border `#cbd5e1`.
- **Destructive:** Background `#ffffff`, text `#b91c1c`, border `1px solid #fecaca`. Hover: `#fef2f2`.
- **Sizing:** Standard `height: 40px`, padding `0 16px`; Compact `height: 32px`, padding `0 12px`.

### Input Fields & Selects
- **Base Canvas:** Surface `#ffffff`, border `1px solid #e2e8f0`, radius `8px`, typography `body-md` (`#0f172a`).
- **Placeholder:** `#64748b`.
- **Hover & Focus:** Hover border shifts to `#cbd5e1`. Focus state transitions to border `#1b357d` and an exterior soft focus glow (`0 0 0 3px #e8ecf8`).
- **Validation:** Error triggers `1px solid #b91c1c` and helper text rendered in `body-sm` (`#b91c1c`).

### Checkboxes & Radio Buttons
- **Control Size:** `16px x 16px` with `4px` radius for checkboxes; circular for radio buttons.
- **Resting:** Border `1.5px solid #cbd5e1`, background `#ffffff`.
- **Selected:** Background `#05174f`, checkmark/bullet `#ffffff`, border `#05174f`.

### Status Badges & Chips
- **Container Structure:** Height `24px`, horizontal padding `8px`, fully rounded (`9999px`), typography `label-sm`.
- **Active / Verified:** Background `#eff6ff`, text `#1e40af`, border `1px solid #dbeafe`.
- **Pending / In Review:** Background `#fffbeb`, text `#92400e`, border `1px solid #fef3c7`.
- **Suspended / Terminated:** Background `#fef2f2`, text `#991b1b`, border `1px solid #fee2e2`.

### Cards & Data Tables
- **Card Containers:** `#ffffff` surface, `1px solid #e2e8f0` border, `16px` (`rounded-lg`) corner radius, padding `24px` (`space-lg`).
- **Table Structure:** Headers use `#f8fafc` background, uppercase `label-sm` text (`#64748b`), vertical cell padding `12px`, horizontal padding `16px`. Rows feature border-bottom `1px solid #f1f5f9` with subtle hover highlighting in `#f8fafc`. Selected rows utilize `#e8ecf8` background with `#05174f` primary selection indicators.

### Enterprise Specific Components
- **Role Permission Matrix:** Grid item with alternating dual-state indicators for Read/Write/Admin access controls, encased in nested `#f8fafc` panels.
- **Audit Timeline Log:** Left-accented rail connecting sequential user activity nodes with relative timestamp badges (`label-sm`).
- **Organization Breadcrumb Bar:** Sticky navigation strip with `#64748b` delimiters leading to top-level administrative groupings.