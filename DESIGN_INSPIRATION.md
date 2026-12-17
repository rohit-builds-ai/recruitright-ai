# Design Inspiration Research Log

Accessed 2026-12-17 by fetching each page (all returned HTTP 200). Only what was in the fetched content is recorded here.

## 1. BoardUI — https://www.boardui.com/
- **What it is:** a React design system for dashboards: 105 components (including 19 charts), 20 Pro templates and 400+ tokens, designed in Figma. Built on React 19, Tailwind CSS v4, React Aria and TanStack Table. Components are installed with a CLI.
- **Licence and pricing (as stated on the page):** a free Starter tier; paid one-time tiers at $179, $249 and $449. The full licence terms were not readable (the page was truncated).
- **Observations:**
  1. The sidebar has search, badges and account controls.
  2. The data table has filter, sort and pagination.
  3. File upload shows validation and progress states.
  4. Charts use count-up headlines and hover focus.
  5. An "agent working" loader shows motion while the AI is busy.
- **Adopted:**
  - A sidebar with count badges (e.g. pending approvals).
  - TanStack-style sortable tables.
  - An upload component with explicit validation and progress states.
  - A visible "agent running" state.
- **Adapted:** we use shadcn/ui (generated on Base UI primitives), not BoardUI's React Aria components. The free tier's component list and licence could not be confirmed, and the shadcn code is copied into the repo under the MIT licence. See ADR-006. BoardUI's component code was not copied.
- **Rejected:** decorative iridescent motion and count-up headline animation. A recruiter dashboard is read for evidence, and motion would distract.

## 2. MotionSites MCP — https://motionsites.ai/mcp
- **What it is:** an MCP connector to a catalogue of "1,000+ Premium Website Design Prompts". It needs a MotionSites account (OAuth sign-in). Connecting is free; the designs require a paid plan.
- **Observations:** the page shows no UI or dashboard patterns, only a four-step setup and the tagline "Keep the web free of AI slop".
- **Decision:** not used. It targets marketing websites, and the content is behind a paid plan. The tagline matches our own rule: no generic AI-dashboard decoration.

## 3. Toools.design MCP — https://www.toools.design/mcp
- **What it is:** a read-only MCP server for a directory of 2,589 design tools in 18 categories (`search_tools`, `list_categories`, `get_category`). Free, with no account needed.
- **Observations:** a plain directory page; no component, typography or colour patterns to study.
- **Decision:** not used for the UI. It could help find tools later, but it is not a design source.

## Resulting direction
A calm, light-first B2B interface: a neutral slate surface, one restrained indigo accent, semantic status colours that always come with an icon and a text label, the Inter typeface, dense but readable tables, and an evidence panel beside every AI output. Motion is limited to 120–200 ms state transitions and respects `prefers-reduced-motion`.
