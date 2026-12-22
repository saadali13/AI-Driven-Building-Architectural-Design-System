# ADR web1-001: Night Studio theme, token mapping, and the 3D hero

Date: 5 Dec 2026 · Status: proposed (Phase 1 of docs/handoff/2026-12-06_website-1.md, awaiting approval)

## Context
Saad chose the "Night Studio" palette for Website 1, dark by default. About 1,500 class usages across the
app (`text-ink-900` ×538, `border-line` ×241, `bg-white` ×323…) were written for the old light theme, and the
role apps are restyled only in Phase 4.

## Decisions
1. **Tokens through CSS variables.** `@theme inline` maps every Tailwind colour token (`ink-900`, `slate-500`,
   `surface`, `paper`, `line`, `accent`…) to a CSS variable. Night Studio is `:root` / `data-theme="dark"`;
   the old light palette stays as `data-theme="light"` (Settings > Theme). Default preference is `dark`.
2. **Compatibility layer, not a rewrite.** One unlayered block in `index.css` remaps the old light-only
   classes in dark mode (`bg-white`, `bg-ink-900` fills, `*-50` tinted panels, `text-*-700/800/900`) so the
   role apps stay readable until Phase 4. `.paper-card` / `.paper-sheet-preserve` keep dark ink on #ECE7DD.
3. **Lime = action.** `Button` primary and accent are lime with #0E1113 text. Links and secondary actions use
   cream text with an underline, never lime text. On paper, the accent becomes #3D6B00 (5.2:1).
4. **Fonts self-hosted.** Inter (variable) and Instrument Serif as woff2 in `public/fonts/` (OFL, licences
   alongside). The Google Fonts link is removed; mono falls back to system monospace.
5. **3D hero from real data.** The hero builds the 10 Marla gallery house from its scene JSON
   (`public/hero/scene3d_10m.json`, copied from `output/web_generated/…_184dcc`) with the workspace builder
   (`buildHouse`, now exported). Interior furniture, stairs and door leaves are skipped. The 3D starts on the
   visitor's first interaction; until then a still render of the same house is shown. Mobile always gets the
   still. Reason: first-load main-thread time (Lighthouse desktop 70 → 99).
6. **Packages.** Added `@react-three/fiber`, `gsap`, `lenis` (approved list). `@react-three/drei` and `zod`
   are not needed yet.

## Consequences
- Role-app pages render dark now with the compatibility layer; some hard-coded hex colours there will look off
  until Phase 4.
- `House3DViewer.tsx` exports a non-component (`buildHouse`): one new `only-export-components` lint warning.
  Moving the builder to its own module would clear it.
