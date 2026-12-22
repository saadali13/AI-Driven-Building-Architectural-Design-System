# ArchiCraft AI Studio — Design System (`DESIGN.md`)

This document records the **current** visual tokens, typography, spacing, and UI primitives implemented in `frontend-v2/src/index.css` and `frontend-v2/src/design-system/`.

## 1. Colour Palette (`src/index.css`)

### CSS Custom Properties (`:root`) & Tailwind `@theme`
| Token | Hex | Usage |
| --- | --- | --- |
| `--ink` / `--color-ink-900` | `#0F1B2D` | Primary ink, dark headers (`WorkspaceLayout`, footer), primary buttons |
| `--color-ink-700` | `#263548` | Secondary dark text, hover states on dark buttons |
| `--primary` / `--color-accent` | `#0F766E` | Primary teal brand accent, active tabs, links, focus rings |
| `--primary-hover` | `#115E59` | Darker teal hover |
| `--primary-soft` / `--color-accent-soft` | `#E6F4F1` | Soft teal tint for active pills, badges, info surfaces |
| `--accent` / `--color-brick` | `#B4532A` | Warm terracotta / brick secondary accent |
| `--accent-soft` / `--color-brick-soft` | `#F6E7DD` | Soft terracotta tint |
| `--sand` / `--color-sand` | `#D9C3A5` | Warm architectural sand highlight |
| `--bg` / `--color-paper` | `#FAF8F5` | Warm off-white page canvas |
| `--surface` / `--color-surface` | `#FFFFFF` | Card, modal, drawer, and toolbar surfaces |
| `--text-2` / `--color-slate-500` | `#475569` | Muted body/metadata text |
| `--border` / `--color-line` | `#E5E1DA` | Hairline borders and dividers |
| `--success` / `--color-success` | `#15803D` | Pass / ready / verified states |
| `--warning` / `--color-warning` | `#B45309` | Warnings, pending, read-only notices |
| `--danger` / `--color-danger` | `#B91C1C` | Errors, destructive actions, SLA breaches |

- **2D Plan Canvas Backdrop**: `#EEF0F3` (neutral architectural drafting backdrop behind white technical SVG sheet).
- **Room Selection / Hover Overlay**: `rgba(37, 99, 235, 0.08–0.10)` fill with `#2563EB` outline.

## 2. Typography
- **Sans (`--font-sans`)**: `'Inter', system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif`
- **Mono (`--font-mono`)**: `'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace`
- **Numeric Alignment**: `.tabular-nums` (`font-variant-numeric: tabular-nums`) used for dimensions, PKR amounts, percentages, and counts.
- **Scale**:
  - Page / Hero headings: `text-xl` (`20px`) to `text-4xl` (`36px+`), `font-bold`, `text-ink-900`
  - Section / Card titles: `text-sm` (`14px`) to `text-base` (`16px`), `font-bold`
  - Body / Form controls: `text-xs` (`12px`) to `text-sm` (`14px`)
  - Metadata / Technical badges: `text-[10px]`–`text-xs`, often `font-mono`

## 3. Spacing, Radii & Elevation
- **Container Max Width**: `max-w-[1200px]` on public/marketing pages (`px-4 sm:px-6`).
- **Radii**:
  - Buttons & Inputs: `rounded-[6px]` (or `rounded-[8px]` for larger cards/modals)
  - Cards: `rounded-[10px]` or `rounded-[12px]`
  - Badges & Chips: `rounded-full` or `rounded-[6px]`
- **Card Padding (`Card.tsx`)**:
  - `none`: `0` · `sm`: `p-4` (`16px`) · `md`: `p-5` (`20px`) · `lg`: `p-6` (`24px`)
- **Shadows**:
  - Cards: `shadow-[0_1px_2px_rgba(15,27,45,0.04)]`
  - Elevated modals / drawers: `shadow-sm` / `shadow-md`

## 4. Core Design-System Primitives (`src/design-system/`)
| Component | File | Variants / Notes |
| --- | --- | --- |
| `Button` | `Button.tsx` | `variant`: `primary` \| `accent` \| `secondary` \| `ghost` \| `danger`; `size`: `sm` \| `md` \| `lg`; `loading`, `leftIcon`, `rightIcon`, `focus-visible:ring-2 focus-visible:ring-accent` |
| `Card`, `Badge` | `Card.tsx` | `Card` (`padding`), `Badge` (`tone`: `neutral` \| `accent` \| `success` \| `warning` \| `danger` \| `ink`) |
| `Input` | `Input.tsx` | Labeled text/password input with `hint`, `error`, `rightAdornment` |
| `Select` | `Select.tsx` | Labeled `<select>` dropdown |
| `Tabs` | `Tabs.tsx` | Horizontal tab bar with active underline/pill styling |
| `Modal`, `ConfirmDialog` | `Modal.tsx` | Accessible dialog (`role="dialog"`, `aria-modal="true"`) |
| `Tooltip`, `Toast` | `Feedback.tsx` | Feedback overlays and status toasts |
| `EmptyState`, `Skeleton`, `PageHeader`, `StatCard`, `Stepper` | `LayoutPrimitives.tsx` | Shared layout, loading, KPI, and multi-step primitives |

## 5. Glass, Dark Mode & Motion Tokens (Part 2)
- **Glass (`--glass-*`)**:
  - Light: `--glass-bg: rgba(255, 255, 255, 0.80)`, `--glass-bg-fallback: rgba(255, 255, 255, 0.96)`, `--glass-border: rgba(15, 27, 45, 0.10)`, `--glass-blur: 14px`
  - Dark: `--glass-bg: rgba(19, 28, 43, 0.80)`, `--glass-bg-fallback: rgba(19, 28, 43, 0.96)`, `--glass-border: rgba(255, 255, 255, 0.12)`
- **Dark Mode (`:root[data-theme="dark"]`)**:
  - `--bg: #0B111B`, `--surface: #131C2B`, `--ink: #F1F5F9`, `--text-2: #94A3B8`, `--border: #243247`, `--primary: #14B8A6`, `--accent: #E07A4F`.
  - Architectural sheet containers (`.paper-sheet-preserve`) remain crisp white `#FFFFFF` with `#0F1B2D` ink in dark mode so technical drawings stay legible.
- **Motion Durations & Easings**:
  - `--dur-ui: 180ms` (page transitions, button press `0.98`, toasts)
  - `--dur-panel: 240ms` (drawers/modals spring: `stiffness: 400, damping: 30`)
  - `--dur-marketing: 520ms`
  - `--ease-out-expo: cubic-bezier(0.16, 1, 0.3, 1)`
  - Respects `@media (prefers-reduced-motion: reduce)` across all animations and React Bits components.
