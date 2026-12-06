---
name: Redis Cache Lab
description: Cache-aside · Write-through · Live PostgreSQL + Redis
colors:
  stainless: "#dfe3e3"
  stainless-deep: "#cfd5d5"
  steel-rule: "#b9c1c1"
  ticket-paper: "#fbfaf6"
  ticket-paper-shade: "#f2f0e8"
  kitchen-floor: "#e9eceb"
  paper-rule: "#ddd9cc"
  print-ink: "#1d1d1b"
  faded-ink: "#55544e"
  redis-line: "#2f7a5b"
  redis-line-ink: "#225a43"
  redis-tint: "#e3efe8"
  redis-ramp-dark: "#1f5a42"
  redis-ramp-light: "#8cc0a6"
  postgres-line: "#2c5aa0"
  postgres-tint: "#e4ebf6"
  heat-lamp: "#e8a33d"
  heat-lamp-tint: "#fbecd2"
  stale-red: "#c8321e"
  stale-red-tint: "#f8e1dc"
  field-white: "#ffffff"
typography:
  display:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "64px"
    fontWeight: 800
    lineHeight: 1
    letterSpacing: "-0.03em"
  headline:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "28px"
    fontWeight: 800
    lineHeight: 1.1
    letterSpacing: "-0.02em"
  number:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "30px"
    fontWeight: 800
    lineHeight: 1.1
    letterSpacing: "-0.02em"
    fontFeature: "\"tnum\""
  title:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "18px"
    fontWeight: 700
  body:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.45
    fontFeature: "\"tnum\""
  label:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 600
  station:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 800
    letterSpacing: "0.06em"
  mono:
    fontFamily: "JetBrains Mono, ui-monospace, monospace"
    fontSize: "14px"
    fontWeight: 400
rounded:
  square: "0px"
  tag: "2px"
  control: "3px"
  pill: "99px"
  roundel: "50%"
spacing:
  xs: "4px"
  sm: "8px"
  md: "14px"
  lg: "18px"
  xl: "24px"
components:
  button:
    backgroundColor: "{colors.ticket-paper}"
    textColor: "{colors.print-ink}"
    typography: "{typography.label}"
    rounded: "{rounded.control}"
    padding: "8px 14px"
    height: "38px"
  button-hover:
    backgroundColor: "{colors.ticket-paper-shade}"
  button-selected:
    backgroundColor: "{colors.print-ink}"
    textColor: "{colors.ticket-paper}"
  button-primary:
    backgroundColor: "{colors.print-ink}"
    textColor: "{colors.ticket-paper}"
    typography: "{typography.body}"
    rounded: "{rounded.control}"
    height: "46px"
    width: "100%"
  input:
    backgroundColor: "{colors.field-white}"
    textColor: "{colors.print-ink}"
    rounded: "{rounded.control}"
    padding: "8px 10px"
    height: "38px"
  panel:
    backgroundColor: "{colors.ticket-paper}"
    rounded: "{rounded.square}"
  panel-header-redis:
    backgroundColor: "{colors.redis-tint}"
    textColor: "{colors.redis-line-ink}"
    typography: "{typography.title}"
    padding: "12px 16px"
  panel-header-postgres:
    backgroundColor: "{colors.postgres-tint}"
    textColor: "{colors.postgres-line}"
    typography: "{typography.title}"
    padding: "12px 16px"
  ticket:
    backgroundColor: "{colors.ticket-paper}"
    textColor: "{colors.print-ink}"
    typography: "{typography.mono}"
    rounded: "{rounded.tag}"
    padding: "7px 12px"
  ticket-tag-live:
    backgroundColor: "{colors.heat-lamp}"
    textColor: "{colors.print-ink}"
    rounded: "{rounded.tag}"
    padding: "1px 7px"
  badge-hit:
    backgroundColor: "{colors.redis-line}"
    textColor: "{colors.field-white}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    padding: "2px 10px"
  badge-miss:
    backgroundColor: "{colors.postgres-line}"
    textColor: "{colors.field-white}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    padding: "2px 10px"
  hitmiss-hit:
    backgroundColor: "{colors.redis-line}"
    textColor: "{colors.field-white}"
    typography: "{typography.display}"
    rounded: "{rounded.control}"
  hitmiss-miss:
    backgroundColor: "{colors.postgres-line}"
    textColor: "{colors.field-white}"
    typography: "{typography.display}"
    rounded: "{rounded.control}"
  banner-stale:
    backgroundColor: "{colors.stale-red}"
    textColor: "{colors.field-white}"
    typography: "{typography.label}"
    rounded: "{rounded.control}"
    padding: "10px 12px"
---

# Design System: Redis Cache Lab

## Overview

**Creative North Star: "The Kitchen Pass on a Transit Line"**

Every request is an order ticket that rides a two-colour transit line. A hit runs express from the pass (Redis); a miss stops at every station down to the walk-in (PostgreSQL). The page is a working kitchen, not a dashboard. A brushed-stainless band holds the controls and the rail. Below it, thermal-ticket paper panels hold the counters, the cached entry and the table. Everything else exists to answer one question after each click: what just happened, and where.

The surface is dense and built for one operator who predicts each result before clicking. Colour carries meaning, never decoration. Each store owns one line colour, and that colour marks its line segment, its roundel, its panel top rule, its source pill and its HIT or MISS block. Heat-lamp amber appears only on the thing that just happened and then fades. Red appears only for stale data and errors. Numbers are real, tabular and large.

Depth is mostly flat: paper on stainless, separated by hairline rules. Soft shadows appear only where a physical object sits above the surface (the clipped ticket, a hovered button, the dialog) or as part of the transient glow.

**Key Characteristics:**
- Two-tone shell: stainless band above, paper panels below, on a pale kitchen floor.
- One line colour per store, used everywhere that store appears.
- Amber is an event, not a colour: it lights, then fades.
- Square-cornered panels with a 4px line-coloured top rule.
- Archivo for UI with tabular figures; JetBrains Mono for tickets, JSON, SQL and history.
- Minimum text 14px; key numbers 30px; the HIT/MISS verdict 64px.

## Colors

A cool stainless-and-paper neutral base carrying two line colours, one transient heat-lamp accent and one alarm red.

### Primary
- **Redis Line Green** (`redis-line`): the Redis store. Its rail segment (API to Redis), the Redis roundel ring, the lit Redis roundel on a hit, the dashed express loop, the Redis panel's top rule, HIT badges, the REDIS source pill, the HIT verdict block and the hit counters. `redis-line-ink` is the darker text form for station and header labels on light grounds; `redis-tint` fills the Redis panel header. `redis-ramp-dark` and `redis-ramp-light` exist only as the ends of the TTL bar gradient.

### Secondary
- **Postgres Line Blue** (`postgres-line`): the PostgreSQL store. Its rail segment (Redis to PostgreSQL), its roundel ring, its panel top rule, MISS badges, the POSTGRESQL source pill, the MISS verdict block, miss and read counters, and the stampede bars. `postgres-tint` fills its panel header and the SQL query log.

### Tertiary
- **Heat-Lamp Amber** (`heat-lamp`): only for "just happened". The stations lit in path order, the riding ticket tag on the rail, the live ticket number, the 2px panel glow, the most recent LRU key and the notice dot. `heat-lamp-tint` is the background of the table row flash.
- **Stale Red** (`stale-red`): only for stale data and errors. The stale banner, the stale verdict subline, error badges, disconnected status, error log lines and dialog errors.

### Neutral
- **Brushed Stainless** (`stainless`): the header band holding title, controls and rail. `steel-rule` is its bottom border and the default log dot and scrollbar colour.
- **Thermal Ticket Paper** (`ticket-paper`): panels, tickets, buttons and the dialog. `ticket-paper-shade` fills the neutral panel header, idle verdict block, code blocks, button hover and the empty TTL track.
- **Kitchen Floor** (`kitchen-floor`): the page background behind the panels.
- **Paper Rule** (`paper-rule`): panel borders, row dividers, log dividers and dashed subsection rules.
- **Print Ink** (`print-ink`): all primary text, the Client/API segment and roundels, default panel top rule, primary and selected buttons, and the focus ring and caret.
- **Faded Ink** (`faded-ink`): secondary text, counter captions, section labels and table headings.
- **Field White** (`field-white`): input fields, counter tiles inside store panels, cached-entry cards, LRU keys and text on filled line-colour blocks.

### Named Rules
**The Heat-Lamp Rule.** Amber marks only what just happened, and it always goes away: stations clear 400ms after the last stop, the panel glow lasts 320ms, the row flash 900ms, the notice 4s. If an amber element is still there when nothing is happening, it is wrong. Focus, selection state and buttons are never amber.

**The One Line Per Store Rule.** Redis is always green and PostgreSQL is always blue: segment, roundel, top rule, header, pill, badge, verdict and counter. Never swap them and never introduce a third store colour.

**The Alarm Rule.** Red is reserved for stale data and errors. A neutral or successful state never uses red.

## Typography

**Display Font:** Archivo (variable 100–900, self-hosted; fallback system-ui, sans-serif)
**Body Font:** Archivo
**Label/Mono Font:** JetBrains Mono (variable 100–800, self-hosted; fallback ui-monospace, monospace)

**Character:** Archivo is a sturdy grotesque that reads like kitchen and transit signage at heavy weights, set with tabular figures on the body so counters do not jitter. JetBrains Mono is the printer on the ticket: request lines, JSON, SQL, history and LRU keys.

### Hierarchy
- **Display** (800, 64px, 1, -0.03em; 48px under 600px): the HIT / MISS / IDLE verdict only.
- **Headline** (800, 28px, 1.1, -0.02em; 24px under 600px): the page title.
- **Number** (800, 30px, 1.1, -0.02em): every counter value and the TTL readout.
- **Title** (700, 18px): panel and dialog headings, with a badge on the right.
- **Body** (400, 16px, 1.45): base text and the flow sentence under the rail (set at 600).
- **Label** (600, 14px): buttons, control group labels, subsection headings in faded ink with a dashed rule, badges, pills and form labels. The verdict subline uses 14px uppercase at 0.04em.
- **Station** (800, 14px, 0.06em, uppercase): the station names on the rail, coloured by store.
- **Mono** (400, 14px): ticket, JSON, SQL, request history and LRU keys.

### Named Rules
**The 14px Floor Rule.** No text is smaller than 14px. Under 600px the rail shortens POSTGRESQL to PG rather than shrinking it.

**The Tabular Rule.** Every figure is tabular (`font-variant-numeric: tabular-nums` on the body), so live counters and latencies never shift width.

## Layout

Three bands, top to bottom. The stainless band (16px 24px padding) holds the title block and a wrapping row of control groups (segmented mode, segmented TTL, demo buttons) with the notice line under them. The rail sits in the same band: a 4-column station grid joined by 6px line segments, the clipped ticket pinned above it, the express loop arcing between API and Redis, and the centred flow sentence below.

Below the band, three equal paper columns (gap 18px, padding 20px 24px) for Client/API, Redis and PostgreSQL. Advanced demo panels appear underneath in an auto-fit grid (min 320px). Inside panels, rhythm comes from 14px steps: 14–16px panel padding, 14px between blocks, 8px between controls and counter tiles, 22px before each subsection heading.

Responsive: under 1100px the five request counters wrap to 3 columns. Under 900px the columns stack to one. Under 600px padding drops to 14px, the ticket leaves its absolute position and sits above the rail, station subtitles hide, counters run 2-up and the action grid becomes one column.

## Elevation & Depth

Mostly flat, with physical lift only where an object sits on the surface. Panels rest on the floor with a 1px paper rule and a near-invisible contact shadow. The clipped ticket floats above the rail. Buttons lift slightly on hover and press down 1px when active. The dialog is the one high surface, over a dimmed backdrop. All shadows are soft and ink-tinted; there are no hard offset shadows.

### Shadow Vocabulary
- **Panel contact** (`box-shadow: 0 1px 2px #1d1d1b0f`): every panel at rest.
- **Ticket lift** (`box-shadow: 0 3px 10px #1d1d1b1a`): the live ticket above the rail; removed when idle.
- **Button hover** (`box-shadow: 0 2px 6px #1d1d1b1f`): hover only; cleared on press.
- **Station lit** (`box-shadow: 0 2px 6px #1d1d1b33`): a lit roundel, scaled to 1.18.
- **Panel glow** (`box-shadow: 0 0 0 2px #e8a33d, 0 4px 14px #1d1d1b1f`): a transient 320ms amber ring when the request reaches that store.
- **Dialog** (`box-shadow: 0 18px 50px #1d1d1b40`): the add/update/delete dialog, over a `#1d1d1b66` backdrop.

### Named Rules
**The Lift Means Live Rule.** Shadow says "this object is in play". The idle ticket drops its shadow and goes dashed, and the panel glow clears once the request moves on.

## Shapes

Square and lightly-cornered. Panels have square corners (0) with a 4px top rule in the store's line colour (ink for Client/API and the demo panels). Controls, cards, banners and the verdict block use a 3px corner. Ticket tags, LRU keys and code blocks use 2px. Badges and pills are full capsules (99px). Station roundels are circles: 28px with a 7px ring in the store colour. Segmented controls join buttons edge to edge, keeping the 3px corner only on the outer ends.

Dashed strokes are a deliberate part of the vocabulary: the 3px dashed express loop, the dashed idle ticket, the dashed empty-state box and the dashed rule under subsection headings. The TTL bar is masked into 12 segments with 3px gaps as a functional time scale.

## Components

### Buttons
Printed and plain: ink outline on paper, heavy label.
- **Shape:** gentle 3px corner, 38px minimum height, 1px ink border.
- **Default:** paper fill, ink 600-weight label, 8px 14px padding.
- **Hover / Focus / Active:** shade fill plus a soft lift shadow on hover; a 3px ink outline offset 2px on focus; 1px press-down with no shadow on active. Transitions use 220ms `cubic-bezier(.16,1,.3,1)`. Disabled is 45% opacity.
- **Selected (segmented):** ink fill with paper text.
- **Primary:** GET DATA. Ink fill, paper text, full width, 46px tall, 16px label at 0.02em.

### Chips (badges and pills)
- **Style:** 14px 600 label in a 99px capsule with 2px 10px padding and a 1px rule border.
- **State:** hit is green fill, miss is blue fill, error and disconnected are red fill, connected is white with a green label. Source pills fill with the serving store's line colour. The "browser-only simulation" pill uses the paper shade.

### Cards / Containers
- **Corner Style:** square (0) for panels; 3px for the cached-entry card and counter tiles.
- **Background:** ticket paper; store panel headers take the store tint, others the paper shade.
- **Shadow Strategy:** panel contact at rest, amber glow in transit (see Elevation & Depth).
- **Border:** 1px paper rule with a 4px line-coloured top rule. The cached-entry card has a 1px ink border on white.
- **Internal Padding:** 12px 16px header, 14px 16px 18px body.

### Inputs / Fields
- **Style:** white field, 1px steel rule border, 3px corner, 38px tall, 8px 10px padding. Selects use a drawn ink chevron. Number spinners are hidden.
- **Focus:** the global 3px ink outline; ink caret.
- **Error / Disabled:** dialog errors appear as a 14px red 600 line below the fields.

### Navigation
None. The stainless band's control groups are the only chrome: a faded-ink label, then a segmented control or a row of buttons.

### The Rail (signature component)
Four station roundels (CLIENT, API, REDIS "the pass", POSTGRESQL "the walk-in") on one line. The segments are ink from Client to API, green from API to Redis and blue from Redis to PostgreSQL. On a request, stations light amber in path order 72ms apart, while an amber mono tag rides the line above them. On a hit, the Redis roundel lights green and the dashed green express loop rises. All of it clears 400ms after the last stop. The flow sentence below the rail states the result in words.

### The Order Ticket
A paper slip pinned above the rail, set in mono. It shows the amber ticket number, the request, the time, the status tag (green HIT, blue MISS, red error) and the latency. A new ticket clips in over 420ms. When idle it turns dashed, transparent and shadowless.

### Verdict Block
The 64px HIT / MISS / IDLE word over a 14px uppercase meaning line. It fills green on a hit and blue on a miss, with the paper shade when idle. On a stale hit, the subline turns red.

### TTL Ramp
A 30px TTL readout above a 14px bar masked into 12 segments. The fill runs a green gradient (ramp dark, line, ramp light) and drains linearly each second, with a 14px scale underneath.

### Request Log
A mono list with 8px store-coloured dots (green hit, blue miss, faded-ink write, red error) and paper-rule dividers. The newest line clips in. It is capped at 200px and scrolls.

## Do's and Don'ts

### Do:
- **Do** use `redis-line` for everything Redis and `postgres-line` for everything PostgreSQL, from rail segment to counter.
- **Do** keep amber transient: light stations 72ms apart and clear them 400ms after the last stop; glow panels for 320ms; flash rows for 900ms.
- **Do** give every panel square corners and a 4px top rule in its owner's line colour (ink when no store owns it).
- **Do** keep focus rings and carets in print ink (3px outline, 2px offset).
- **Do** set every figure tabular, with counters at 30px/800 and nothing below 14px.
- **Do** put request lines, JSON, SQL, history and keys in JetBrains Mono.
- **Do** animate state changes in the 300–600ms range with `cubic-bezier(.16,1,.3,1)`, and drop all animation under `prefers-reduced-motion`.

### Don't:
- **Don't** use amber for focus, selection state, hover or any element that persists at rest.
- **Don't** use red for anything except stale data and errors.
- **Don't** round the panels or swap the top rule for a full coloured border.
- **Don't** add a third line colour or recolour a store for emphasis.
- **Don't** use hard offset shadows; lift is always soft and ink-tinted.
- **Don't** show a number the backend did not report; idle states read "0", "-" or "connecting".
