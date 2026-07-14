# Repository Digital Twin — Design System (Dashboard)

This project is a developer tool, not a consumer app. The design goal is information density and legibility under real use (staring at a graph and a risk report while making a real code change), not visual flourish.

## 1. Theme

- **Default: dark theme.** This is a developer-tool convention (matches the terminal/IDE context it's used alongside) and reduces eye strain for long graph-exploration sessions. Support light mode as a toggle, not the default.
- Avoid pure black backgrounds — use a dark neutral gray (`#0F1115`–`#161A20` range) so graph edges and node borders remain visible without harsh contrast.
- Reserve saturated color for meaning (node type, risk level), not for decoration. Backgrounds and chrome stay neutral gray/near-black in dark mode, neutral white/light gray in light mode.

## 2. Color — semantic, not decorative

Color in this dashboard has two jobs: distinguishing **node types** in the graph, and communicating **risk/confidence** in the impact report. Keep these two color systems visually distinct from each other so they're never ambiguous.

**Node type colors (graph visualization):**

| Node type | Color role | Rationale |
|---|---|---|
| File | Neutral gray/blue | Structural, most common node — should recede, not dominate |
| Function | Teal | Primary unit of interest — most queries center on functions |
| Class | Purple | Distinct from function, same "code structure" family |
| Developer | Amber | People are a different category from code — warm color separates them visually |
| Commit | Muted brown/coral | Historical/time-based, secondary to live structure |
| Test | Green | Matches common "passing/verification" association |

**Risk/confidence colors (impact reports):** use a single traffic-light-adjacent scale, but avoid pure red/green/yellow saturation — use muted versions (e.g., a desaturated red for high risk, muted amber for medium, muted green for low) so the dashboard doesn't read as alarm-heavy. Always pair color with a text label ("High risk," "72% confidence") — never rely on color alone, both for accessibility and because risk scores need to be scannable at a glance in a table, not just a graph.

**Accessibility requirement:** every color-coded distinction (node type, risk level) must also be distinguishable by shape, icon, or label — do not rely on hue alone. At minimum 4.5:1 contrast ratio for all text against its background in both themes.

## 3. Typography

- **UI text (labels, nav, buttons):** a clean sans-serif (system font stack or Inter) — this is a tool, not an editorial product; don't reach for a display font.
- **Code and identifiers (function names, file paths, Cypher-like fragments in evidence):** a monospace font (e.g., JetBrains Mono, or system monospace stack) — always. Never render a function name or file path in the UI sans-serif; it should look and feel like code everywhere it appears.
- **Type scale:** keep it small and restrained — this is a data-dense dashboard, not a marketing page. Body text ~14px, section headers ~16–18px, no oversized hero text anywhere in the app.
- **Line height:** generous for prose (LLM-generated explanations), tighter for code/identifier lists and graph labels.

## 4. Layout principles

- **Three-pane structure works well for this tool:** a query/search bar at top, a graph visualization pane (dominant, left or center), and a structured impact/evidence panel (right, showing answer/evidence/risk score/confidence as the LLM reasoning layer returns them).
- Favor information density over whitespace — this is closer to an IDE or observability dashboard (Grafana-like) than a marketing site. Cramped is worse than sparse, but generous padding "for aesthetics" wastes screen space users need for the graph.
- The graph pane should support zoom/pan and a legend that's always visible (small, corner-anchored) mapping node colors to types — never make the user guess what a color means.

## 5. States to design explicitly (don't leave these as an afterthought)

- **Indexing in progress:** the initial repo indexing can take real time — show a progress indicator with a stage label ("Parsing files… 120/240", "Building graph…", "Embedding functions…"), not a generic spinner. This is also a good place to be honest in the UI about what's happening, matching the project's overall honesty principle.
- **No confident answer:** when the confidence gate triggers (retrieval below threshold), the UI must visibly say so — a distinct, calm state ("No strong match found — answer may be less reliable"), not silently degrade quality without telling the user.
- **Parse failure on a file:** some files will fail to parse (syntax errors, unsupported constructs). Show this as a small, non-blocking notice ("3 files could not be parsed — see log"), not a silent gap in the graph.
- **Empty state:** before any repo is indexed, the dashboard should clearly prompt for a repo path/URL, not show an empty graph pane with no explanation.

## 6. What to avoid

- Gradients, glassmorphism, or heavy shadows — this is a technical tool; keep surfaces flat.
- Cutesy copy or exclamation points in system messages — match the tone of the rest of the project (direct, honest, evidence-based).
- Using color as the only signal for risk or node type — always pair with text/shape.
- Overly large graph nodes/labels that force excessive panning — default zoom level should show a useful neighborhood (2–3 hops) without the user needing to zoom out immediately.
