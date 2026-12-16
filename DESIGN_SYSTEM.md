# Design System

## Design intent
Create a calm, credible, high-quality B2B product interface. The UI should feel deliberate and production-minded rather than like a generic AI-chat template. Favor clarity, information hierarchy, readable density, and evidence visibility.

## Research references
- BoardUI — https://www.boardui.com/ — inspect component patterns and interaction conventions.
- MotionSites MCP — https://motionsites.ai/mcp — inspect motion/interaction examples.
- Toools.design MCP — https://www.toools.design/mcp — inspect visual design references and resources.

The coding agent must record actual observations, URLs/pages inspected, and which ideas were adopted/adapted/rejected in `DESIGN_INSPIRATION.md`. If access is unavailable, mark `Not inspected` and do not claim findings.

## Visual principles
- Strong typographic hierarchy; concise page titles and helpful supporting text.
- Neutral, low-noise surfaces with one restrained accent color and clear semantic status colors.
- Use spacing consistently; align cards, tables, forms, and navigation to a grid.
- Prefer useful data visualization and evidence panels over decorative gradients.
- Avoid excessive glassmorphism, neon effects, oversized rounded cards, and gratuitous animation.
- Keep text contrast WCAG AA where practical; never encode status by color alone.
- Use real product copy, realistic but clearly synthetic demo data, and meaningful empty states.

## Tokens (initial defaults; refine after reference review)
- Spacing scale: 4, 8, 12, 16, 24, 32, 48, 64 px.
- Radius: 6 px controls, 10 px cards, 14 px large panels.
- Typography: system/Inter-like sans serif; body 14–16 px; line height 1.45–1.6.
- Layout: desktop content max width 1440 px; responsive side navigation; mobile single-column.
- Motion: purposeful, short transitions (120–220 ms); respect `prefers-reduced-motion`.
- Focus: visible 2 px focus ring with offset; all actions keyboard reachable.

## Required component states
Buttons: default, hover, focus, disabled, loading.
Inputs: default, focus, invalid, disabled, helper text.
Data views: loading, empty, populated, partial, error.
Dialogs: focus trap, Escape handling, clear cancel/confirm actions.
Notifications: success, warning, error, informational; never rely only on color.

## Accessibility and responsive requirements
- Semantic HTML and correct labels.
- Keyboard-only operation for primary workflows.
- Accessible names for icon-only controls.
- Responsive from 360 px upward; no horizontal overflow on core screens.
- Respect reduced motion and adequate touch target sizes.
- Include accessibility checks in the test plan.

## Required screens
Derive the final screen inventory from the PRD. At minimum include: sign-in/demo entry (if auth exists), main workspace, primary workflow, history/detail view, settings/provider status, and useful empty/error states.
