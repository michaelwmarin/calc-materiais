---
version: 1.0.0
name: CalcMateriais — Architectural Spec Sheet
description: Crisp engineering and construction-material estimation interface for the CalcObra suite. High-contrast slate typography, ceramic-terracotta primary action, architectural teal indicators, and tabular numerals.
colors:
  canvas: "#F6F7F8"
  surface: "#FFFFFF"
  surface-subtle: "#F1F5F9"
  border: "#CBD5E1"
  border-subtle: "#E2E8F0"
  ink: "#0F172A"
  ink-muted: "#475569"
  ink-subtle: "#64748B"
  primary: "#C2410C"
  primary-hover: "#9A3412"
  primary-soft: "#FFF7ED"
  primary-border: "#FDBA74"
  secondary: "#0F766E"
  secondary-soft: "#F0FDFA"
  success: "#15803D"
  success-soft: "#F0FDF4"
  warning: "#B45309"
  warning-soft: "#FFFBEB"
  danger: "#B91C1C"
  danger-soft: "#FEF2F2"
typography:
  headline-lg:
    fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: -0.02em
  headline-md:
    fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
    fontSize: 20px
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: -0.015em
  body-md:
    fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 1.55
  body-sm:
    fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 1.5
  label-md:
    fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 1.3
  mono-metric:
    fontFamily: "system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 1.2
rounded:
  none: 0px
  sm: 4px
  md: 6px
  lg: 8px
  full: 9999px
spacing:
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
  xl: 32px
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "#FFFFFF"
    rounded: "{rounded.md}"
    padding: 10px
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: 10px
  card:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.lg}"
    padding: 20px
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: 10px
---

# CalcMateriais — Design System

## Overview
CalcMateriais is a technical construction material calculation workspace within the **CalcObra** suite. Its visual language draws from architectural drawings, brick masonry, and engineering bills of quantities: crisp 1px borders, generous whitespace, strict tabular numeric alignment, and zero visual clutter.

## Colors
- **Primary (`#C2410C` — Ceramic Terracotta):** Reserved for primary CTAs, active navigation markers, and key material totals. WCAG AA contrast ratio against white exceeds 5.1:1.
- **Secondary (`#0F766E` — Blueprint Teal):** Used for calculation badges, template tags, and informative indicators.
- **Neutrals (`#0F172A`, `#475569`, `#CBD5E1`, `#F6F7F8`, `#FFFFFF`):** Cool slate ink on technical paper canvas for maximum legibility during long take-off sessions.
- **Strictly Forbidden:** Purple, violet, indigo, neon glows, and mesh gradients.

## Typography
- Clean geometric sans-serif system stack for instant, zero-latency deterministic builds and crisp readability across desktop and mobile.
- System font with `tabular-nums` (class `font-mono-metric`), never a device monospace, whose bold `m` can render as a solid block, for all dimensions (`m`, `m²`, `m³`), bag counts (`sacos`), paint volumes (`L`, `latas 18 L`, `galões 3,6 L`), and waste percentages.

## Layout
- Single-line top navigation bar (`64px` height, `max-w-7xl mx-auto`) with standardized CalcObra items: **Obras**, **Minha conta**, **Configurações**, **Sair**.
- Mobile-first responsive stacking (`grid-cols-1` on mobile, structured asymmetric or 2–3 column grids on `md:`/`lg:`).
- Workspace detail view splits cleanly into technical header bar, Cômodos/Superfícies management, and Consolidated Shopping List with live waste percentage adjustment.

## Elevation & Depth
- Flat-first structural hierarchy using crisp `1px` `#E2E8F0` borders and tonal surface separation (`#F6F7F8` canvas vs `#FFFFFF` sheets).
- Subtle slate-tinted elevation reserved strictly for modals and dropdown menus.

## Shapes
- Strict shape consistency: `rounded-lg` (8px) for cards and modals, `rounded-md` (6px) for inputs and buttons, `rounded-full` for compact status/category pills.

## Components
- **Buttons:** High-contrast solid primary (`#C2410C` with white text), crisp bordered secondary, subtle danger outline for destructive actions. Tactile active feedback (`active:scale-[0.98]`), single-line labels.
- **Forms:** Label always above input, explicit error message below, clear focus ring (`ring-2 ring-[#C2410C]/30 border-[#C2410C]`).
- **Modals:** Backdrop with escape-key close, explicit close button, guaranteed state cleanup in `finally` blocks.
- **Icons:** Exclusively `@phosphor-icons/react` (consistent weight, no hand-rolled SVGs, no emojis).

## Do's and Don'ts
- Do align all numeric columns right with `tabular-nums`.
- Do reset loading states and close modals inside `finally` blocks.
- Do clear password and 2FA inputs when unmounting the login screen.
- Do use `window.location.assign(withBasePath('/login'))` on logout to avoid Next.js Router Cache issues.
- Don't use purple/indigo accents or placeholder-only form inputs.
