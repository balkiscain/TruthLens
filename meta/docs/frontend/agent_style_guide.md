---
SECTION_ID: docs.frontend.agent_style_guide
TYPE: note
---

# TruthLens agent style guide (Phase 1)

KIND: spec
IMPL: frontend (to be created), tokens in frontend/src/styles/tokens.css
TESTS: visual review + manual interaction checklist (see TC list)
TEST_RUN: not run yet

## Identity

- Name: TruthLens. Role: a curious, precise research agent. It asks, checks and explains.
- Feel: calm, focused, lit from within. Not a chat app skin, not a game HUD.
- Avoid: chat-bubble clichés, neon gamer glows, stock robot faces, heavy sci-fi grids.
- Central visual: the Orb (an abstract intelligence core), the first thing on screen.

## Color tokens (dark-first)

| Token | Hex | Use |
|---|---|---|
| --tl-bg | #0A0E14 | app background |
| --tl-surface | #121924 | panels, input area |
| --tl-surface-raised | #1A2332 | user bubble, hover surfaces |
| --tl-border | #2A3648 | 1px dividers, input outline at rest |
| --tl-text | #E6EDF5 | primary text |
| --tl-text-muted | #A3B0C2 | secondary text, timestamps |
| --tl-accent | #5EEAD4 | primary accent: send button, focus, orb core |
| --tl-accent-2 | #A78BFA | orb secondary, gradient end |
| --tl-caution | #F5C068 | uncertainty or warnings (later phases) |
| --tl-error | #F87171 | input errors only |

Contrast targets (WCAG 2.1 AA, to be verified in the built UI, not assumed):
- --tl-text on --tl-bg and --tl-surface: at least 4.5:1.
- --tl-text-muted on --tl-surface: at least 4.5:1.
- --tl-accent used as text or outline on --tl-bg: at least 3:1 for UI, 4.5:1 for text.
- Button label on accent fill: dark text (--tl-bg), checked at build time.

## Typography

- Display: Sora (600). Body: Inter (400/500). Mono (message IDs, dev only): JetBrains Mono.
- Arabic fallback: Noto Sans Arabic. French uses Inter (accents supported).
- Scale (px): 12 / 14 / 16 / 20 / 28 / 40. Body 16, line-height 1.55. Agent name 28.
- Self-host or load fonts once. No icon font.

## Spacing and shape

- 4px base grid. Steps: 4, 8, 12, 16, 24, 32, 48.
- Radius: 12 (inputs, cards), 18 (message bubbles), 999 (pills, send button).
- Message max width: 68ch on desktop, 92% of container on mobile.

## Motion

| Motion | Spec |
|---|---|
| Orb breathing | scale 1.00 to 1.04, 6s, ease-in-out, infinite |
| Orb float | translateY 0 to -6px, 8s, ease-in-out, infinite |
| Orb glow | box-shadow/opacity 0.5 to 0.9, 6s, synced with breathing |
| Orb reaction (click) | scale 1.06 then settle, 320ms, cubic-bezier(.34,1.56,.64,1) plus a ripple ring 600ms |
| Message enter | opacity 0 to 1 and translateY 8px to 0, 220ms, ease-out |
| Typing dots | 3 dots, staggered 150ms, 1.2s loop |
| Thinking arcs | orbit 1.4s linear, infinite |

- prefers-reduced-motion: reduce: stop all loops and float; keep fades under 150ms; reaction becomes a color flash only.
- Hover and press on controls: 150ms transition, no layout shift.

## Orb specification

Built in CSS/SVG (no raster asset). Size: 220px desktop, 160px tablet, 120px mobile.

Layers, back to front:
1. Outer halo: radial gradient accent to transparent, blur 24px, opacity from glow.
2. Core: radial gradient, center #5EEAD4 to edge #A78BFA at 70%, to #1A2332 at edge.
3. Two thin orbit arcs in --tl-accent at 40% opacity, rotating in opposite directions.
4. Inner highlight: small white radial at 30% 30%, opacity 0.25.

States:

| State | Trigger | Visual |
|---|---|---|
| Idle | default | breathing, float, slow arcs |
| Ready | after first render | idle plus a small teal status dot |
| Focused | input focused | glow up to 0.9, arcs slightly faster |
| Hover | pointer over orb | glow up, cursor pointer, title "TruthLens" for keyboard users |
| Reacting | click or Enter on orb | reaction motion and ripple |
| Thinking | message sent, awaiting reply | arcs at 1.4s, core brightens, status text "Thinking..." |
| Replying | reply appended | one pulse of 400ms |

The orb is decorative for screen readers (aria-hidden). Its status text is announced through a polite live region. The orb is a button only when it has a click action; the click action in Phase 1 is a reaction, so it is a button with aria-label "TruthLens agent" and a visible focus ring.

## Layout and responsive rules

| Width | Layout |
|---|---|
| 1280px and up (desktop) | two columns: agent panel 38% (orb, name, intro, status), conversation 62% |
| 1024 to 1279 (laptop) | same as desktop, narrower gutters, orb 200px |
| 768 to 1023 (tablet) | stacked: compact agent header (orb 160px, centered) above conversation |
| Under 768 (mobile) | agent header collapses to a row: orb 120px left, name and status right; conversation fills remaining height |

- Input area is always sticky at the bottom of the conversation column.
- Touch targets at least 44x44px on mobile.
- Keyboard: Tab order is orb, conversation, input, send, new conversation.
- Focus ring: 2px solid --tl-accent, 2px offset.

## Conversation and input

- User message: right-aligned, --tl-surface-raised, --tl-text.
- Agent message: left-aligned, --tl-surface, with a 2px --tl-accent left rule. The agent's name appears once per group.
- Empty state: orb centered, one-line intro, three example prompts as pills (clicking fills the input, does not send).
- Input: textarea, auto-grows to 6 lines then scrolls. Enter sends, Shift+Enter newline. Send disabled when the trimmed text is empty.
- Send button states: rest, hover (accent brightens), focus (ring), active (scale 0.97), disabled (muted, no pointer).
- New conversation: a secondary text button in the agent panel (desktop) or header (mobile). It asks to confirm only if at least one message exists.

## Copy (English, Phase 1)

- Intro: "I'm TruthLens. Send me a claim, a headline or a short article, and I'll break it into checkable claims and show what the evidence says."
- Ready label: "Ready".
- Thinking label: "Thinking...".
- Example prompts: "A new battery charges a phone in five seconds.", "La tour Eiffel a été construite en 1889.", a short Arabic example.

## Test cases (for the Phase 1 build)

- TC1 Orb visible and animating on first load, with no console errors.
- TC2 Click on orb plays reaction; reduced-motion users see the color flash instead.
- TC3 Enter sends, Shift+Enter inserts newline, send disabled on empty or whitespace input.
- TC4 Sent message appears in conversation; agent thinking state shows; demo reply appears.
- TC5 New conversation clears messages after confirmation; empty state returns.
- TC6 Messages persist while switching panel focus and resizing the window.
- TC7 Layout at 1440, 1024, 768 and 375px matches the table above with no horizontal scroll.
- TC8 Keyboard-only use reaches every control with a visible focus ring.
- TC9 Contrast checked with a tool on every token pair listed above.

## Notes

- Phase 1 has no themed environments, no backend calls, and no evidence views.
- The orb's color is the only brand color that carries meaning across future phases; keep it stable.
