# Third-party open-source packages and UI patterns

ArchiCraft AI Studio (`frontend-v2/`) uses the following MIT/ISC/Apache-2.0 licensed packages and UI patterns, restyled to our Night Studio design tokens (`src/index.css`):

| Package / Pattern | Licence | Purpose |
|---|---|---|
| `@radix-ui/react-*` (dialog, dropdown-menu, popover, tabs, tooltip, select, checkbox, switch, avatar, scroll-area, collapsible) | MIT | Accessible unstyled UI primitives |
| `cmdk` | MIT | Global `Ctrl+K` command palette |
| `sonner` | MIT | Toast notifications |
| `@tanstack/react-table` | MIT | Sortable, filterable data tables |
| `recharts` | MIT | Cost estimation and analytics charts |
| `react-day-picker` + `date-fns` | MIT | Calendar and date formatting |
| `@dnd-kit/core` + `@dnd-kit/sortable` | MIT | Drag-and-drop kanban/reordering |
| `react-hook-form` + `@hookform/resolvers` + `zod` | MIT | Form state and schema validation |
| `react-zoom-pan-pinch` | MIT | Floor plan zoom and pan controls |
| `react-compare-slider` | MIT | Side-by-side design version comparison |
| `shadcn/ui` & `shadcn-admin` layout patterns | MIT | App shell sidebar, command palette, settings & error page structure (adapted, not imported as a library) |
