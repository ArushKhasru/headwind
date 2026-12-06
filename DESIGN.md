---
name: Headwind
description: Truck routes checked against the weather they will meet, read as a train graph.
colors:
  slate-ink: "#1d2b3a"
  cool-paper: "#eef2f5"
  route-blue: "#2457a6"
  route-blue-deep: "#1d4a8f"
  muted-slate: "#8a99a8"
  idle-slate: "#4b5d6e"
  hairline-rule: "#d3dce4"
  secondary-ink: "#4c5d6d"
  surface-white: "#ffffff"
  rail-rule: "#34475a"
  rail-raised: "#24374a"
  rail-selected: "#2a4157"
  rail-field-stroke: "#465d72"
  rail-text: "#e8eef3"
  rail-soft: "#a9b8c6"
  rail-accent: "#8db0e6"
  warn-amber: "#f3c98b"
  map-land: "#e3e9ee"
  map-water: "#cfdbe5"
  risk-low: "#0f8b8d"
  risk-moderate: "#c98a12"
  risk-high: "#d9631e"
  risk-severe: "#c2262e"
  risk-no-travel: "#6b1f7a"
  unrated-grey: "#7d8b98"
typography:
  display:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "30px"
    fontWeight: 700
    lineHeight: 1.1
  headline:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "26px"
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: "0.01em"
  title:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "18px"
    fontWeight: 600
  title-sm:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 600
    lineHeight: 1.2
  body-lg:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
  body:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
  label:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 500
  figure:
    fontFamily: "Barlow Semi Condensed, Barlow, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 500
    fontFeature: "tnum"
  figure-head:
    fontFamily: "Barlow Semi Condensed, Barlow, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 500
    lineHeight: 1.2
rounded:
  tick: "2px"
  sm: "3px"
  round: "50%"
spacing:
  xxs: "2px"
  xs: "4px"
  cell: "6px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "20px"
  xxl: "24px"
components:
  button-primary:
    backgroundColor: "{colors.route-blue}"
    textColor: "{colors.surface-white}"
    typography: "{typography.body-lg}"
    rounded: "{rounded.sm}"
    padding: "8px 16px"
  button-primary-hover:
    backgroundColor: "{colors.route-blue-deep}"
  button-primary-disabled:
    backgroundColor: "{colors.rail-rule}"
    textColor: "{colors.rail-soft}"
  input-rail:
    backgroundColor: "{colors.rail-raised}"
    textColor: "{colors.rail-text}"
    rounded: "{rounded.sm}"
  route-chip:
    backgroundColor: "{colors.idle-slate}"
    textColor: "{colors.surface-white}"
    rounded: "{rounded.tick}"
    size: "22px"
  route-chip-selected:
    backgroundColor: "{colors.route-blue}"
    textColor: "{colors.surface-white}"
    rounded: "{rounded.tick}"
    size: "22px"
  timetable-row-selected:
    backgroundColor: "{colors.rail-selected}"
    textColor: "{colors.rail-text}"
    typography: "{typography.figure}"
    padding: "8px 6px"
  timetable-row-hover:
    backgroundColor: "{colors.rail-raised}"
  play-button:
    backgroundColor: "{colors.slate-ink}"
    textColor: "{colors.surface-white}"
    rounded: "{rounded.sm}"
  map-legend:
    backgroundColor: "{colors.surface-white}"
    textColor: "{colors.slate-ink}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "8px 12px"
  truck-marker:
    backgroundColor: "{colors.idle-slate}"
    textColor: "{colors.surface-white}"
    rounded: "{rounded.round}"
    size: "26px"
  truck-marker-selected:
    backgroundColor: "{colors.route-blue}"
    textColor: "{colors.surface-white}"
    rounded: "{rounded.round}"
    size: "26px"
---

# Design System: Headwind

## Overview

**Creative North Star: "The Train Graph"**

Headwind reads like a railway dispatcher's desk: a printed timetable on a slate rail, a time–distance chart in the style of a Marey train graph, and a map recoloured to cool paper. Every route is a line in two spaces at once, miles against hours on the graph and road against terrain on the map, and one hour cursor moves through both. The system is dense, ruled and quiet; colour is spent on exactly two things, the selected route and the weather risk it meets.

The shell is flat. A dark slate rail (400px on desktop) holds the trip form, the decision and the ruled route timetable, separated by 1px rules rather than cards. The work area is a paper-toned map above a white strip carrying the train graph, the hour slider and the at-this-hour readout. Depth appears only on objects that float over the map. Motion is functional: Play advances one hour at a steady beat, the map fits a new plan once, and nothing moves for decoration.

Risk is a fixed five-step scale plus a hatched Unrated state, always shown with its word. A missing forecast leaves a checkpoint unrated (hatched in the UI, transparent on the forecast shading), while a known No Travel still paints and still blocks its stretch.

**Key Characteristics:**
- Slate rail, cool paper ground, white instrument strip.
- One route blue for the selected route; every other route is muted slate.
- One fixed risk scale everywhere, swatch plus word, Unrated hatched.
- Timetable figures in Barlow Semi Condensed with tabular numerals.
- 1px rules, 2–3px corners, no shadows on the shell.
- A single shared hour cursor drives graph, map shading, truck markers and readout.

## Colors

A cool slate-and-paper neutral field with one blue for selection and a five-step risk scale that is the only other source of saturated colour.

### Primary
- **Route Blue** (route-blue): the selected route only, as its map line (5px over a 9px white casing), its train-graph line (3px), its route chip, truck marker and route tag outline; also the single primary action ("Plan routes") and the light-surface focus ring. Hover on the action deepens to **Deep Route Blue** (route-blue-deep).
- **Rail Accent Blue** (rail-accent): route blue lifted for the dark rail, used as the rail's MUI primary (toggle selection, input focus, switch) and the focus outline on rail table rows.

### Neutral
- **Slate Ink** (slate-ink): the rail background, primary text on light surfaces, the train-graph hour cursor and zero-mile baseline, the Play button and slider thumb ring, the focused-checkpoint ring on the map.
- **Cool Paper** (cool-paper): page ground and map background; the basemap's warm grey is recoloured to it, with **Map Land** (map-land) for parks, landcover and buildings and **Map Water** (map-water) for water.
- **Surface White** (surface-white): the train-graph strip, the map legend, checkpoint popups, route casings and checkpoint strokes.
- **Muted Slate** (muted-slate): unselected route lines, unselected checkpoints and unselected route tag outlines.
- **Idle Slate** (idle-slate): unselected route chips and truck markers, unselected truck dots on the graph.
- **Hairline Rule** (hairline-rule): every 1px rule on light surfaces: the strip's top border, six-hour gridlines, readout dividers, legend border, map control border, slider rail.
- **Secondary Ink** (secondary-ink): secondary text and axis labels on light surfaces.
- **Rail Text / Rail Soft** (rail-text, rail-soft): primary and secondary text on the rail.
- **Rail Rule** (rail-rule): 1px rules between rail sections and table rows; also the disabled action fill.
- **Rail Raised / Rail Selected** (rail-raised, rail-selected): field fill and row hover; selected timetable row.
- **Warn Amber** (warn-amber): warnings and errors in the rail, paired with the warning icon.

### Tertiary: the risk scale
- **Low Teal** (risk-low), **Moderate Amber** (risk-moderate), **High Orange** (risk-high), **Severe Red** (risk-severe), **No Travel Plum** (risk-no-travel).
- **Unrated Grey** (unrated-grey): drawn as a 135° hatch (2px stripe, 2px gap) inside a 1px outline, never as a flat fill.

### Named Rules
**The One Blue Rule.** Route blue marks the selected route, the one primary action and the focus ring. Unselected routes are muted slate in every view. Never give each route its own colour.

**The Fixed Scale Rule.** The five risk colours mean the same thing on the map, the graph, the tables, the legend and the popup, and they always appear with their word (Low, Moderate, High, Severe, No Travel). Risk is never told by colour alone.

**The Hatched Unknown Rule.** Unrated is a hatch, not a sixth colour. Forecast shading leaves Low and missing hours transparent; Moderate to No Travel step up in opacity (0.34, 0.42, 0.48, 0.55) so worse weather reads stronger.

## Typography

**Display Font:** Barlow (with system-ui, sans-serif), weights 400/500/600/700
**Figure Font:** Barlow Semi Condensed (with Barlow, system-ui), weights 500/600/700 (700 for route letters on chips, map tags and truck markers)

**Character:** A road-sign grotesque for words and its semi-condensed sibling for numbers, so timetable columns stay narrow and aligned like a printed schedule.

### Hierarchy
- **Display** (700, 30px, 1.1): the decision line, "Take Route A".
- **Headline** (700, 26px, 1.1, +0.01em): the Headwind wordmark, and the "No recommendation" state.
- **Title** (600, 18px): the train-graph heading and loading/error status lines.
- **Title Small** (600–700, 16px, 1.2): checkpoint list heading, readout clock, popup heading.
- **Body Large** (400, 15px): route summary under the decision; the primary button label (600).
- **Body** (400, 14px): notes, reasons, popup text.
- **Label** (500, 13px): legend items, field captions, graph notes, the ranking footnote.
- **Figure** (500, 14px, tabular): every timetable cell, readout figures and graph labels (12–13px).
- **Figure Head** (500, 12px, 1.2): table column headers in rail soft.

### Named Rules
**The Timetable Figures Rule.** Numbers that are compared (times, miles, risk miles, wind, rain, snow, axis ticks) use the figure font with tabular numerals and right alignment. The body is tabular-nums by default.

**The Sentence-Case Rule.** Buttons, headings and labels are sentence case with no added tracking; MUI's uppercase button style is switched off.

## Layout

Desktop (MUI md, 900px and up) is a two-column grid at full viewport height: a 400px slate rail spanning both rows on the left, and on the right the map filling the remaining height above an auto-height white strip. The rail scrolls on its own; its sections share 24px horizontal and 20px vertical padding with a 1px rail rule between them. The strip holds the train graph (190px tall, plot margins 56/20/30/26) beside a 300px readout column, with Play and the slider aligned to the plot's left margin so the slider spans exactly the plotted hours. The strip sizes itself with container queries, not the viewport: the readout sits beside the graph when the strip is 760px or wider and below it otherwise, with its route rows in three columns between 440px and 759px.

Mobile stacks in reading order: rail (header, form or trip summary, decision, timetable), map at 62vh, the train graph strip with its readout below it, then the checkpoint table on a slate section at the bottom. The checkpoint table moves out of the rail on mobile rather than being hidden. Checkpoint details never float on mobile: a checkpoint tapped on the map opens a details panel across the bottom of the map (it takes the legend's place while open), and a row tapped in the checkpoint table opens the same details inline under that row.

Spacing is MUI's 8px unit, used in half steps: 4px gaps between swatch and word, 6px table cell padding, 8px row padding, 12px form gaps, 16px and 24px section padding. Density is deliberate: tables are compact and ruled, not padded into cards.

**The Shared Cursor Rule.** One hour value drives the slider, the graph cursor, the truck markers, the forecast shading and the readout. Dragging the graph, dragging or keying the slider, choosing a checkpoint and Play all write the same value.

## Elevation & Depth

The shell is flat: rail, strip, timetable, form and legend have no shadows and separate by tone and 1px rules. MUI Paper is elevation 0 and ripple is off. Depth exists only for things floating over the map, and for the slider thumb's focus halo.

### Shadow Vocabulary
- **Popup lift** (`box-shadow: 0 6px 20px rgb(29 43 58 / 0.18)`): the checkpoint details popup on the map.
- **Marker lift** (`box-shadow: 0 2px 6px rgb(29 43 58 / 0.35)`): truck markers, so they sit above lines and labels.
- **Thumb halo** (`box-shadow: 0 0 0 6px rgb(36 87 166 / 0.18)`): slider thumb on hover and keyboard focus.

### Named Rules
**The Flat Shell Rule.** Nothing in the rail or the strip casts a shadow. Only map-floating objects (popup, truck markers) are lifted.

**The Labels On Top Rule.** App map layers (shading, casings, lines, checkpoints, route tags) are inserted below the basemap's first symbol layer, so place and road labels stay readable; route tags are line-placed symbols that give way to place labels like road shields.

## Shapes

Small, square-shouldered geometry. The theme radius is 3px (fields, buttons, toggles, Play, legend, popup, map control group). Route chips, risk swatches and map route tags use a tighter 2px. The one round form is the truck marker, a 26px circle with a 2px white ring, which marks a moving vehicle against the square route tags. Lines are 1px rules; train-graph routes are 1.75px (unselected) and 3px (selected), with a 2-on-4 dotted line for a truck waiting after arrival. Icons are one authored set on a 20px grid with a 1.75 stroke and round joins.

## Components

### Buttons
Plain and decisive.
- **Shape:** 3px corners.
- **Primary:** route blue fill, white 15px/600 label, 8px vertical padding, full width at the foot of the form; no elevation.
- **Hover / Focus:** fill deepens to route-blue-deep; keyboard focus shows the 2px outline at 2px offset.
- **Disabled / busy:** rail-rule fill with rail-soft text; label reads "Planning…".
- **Secondary:** "Edit trip" is a small outlined button in rail accent blue beside the trip summary; "Cancel edits" is a full-width text button under the form when editing.
- **Icon buttons:** swap and close use secondary text colour; Play is a slate-ink square with a white glyph, hovering to a lighter slate.

### Segmented toggle
- **Style:** full-width MUI toggle group in the rail theme, 600-weight "10 mi / 25 mi / 50 mi", 4px vertical padding, 3px outer corners; the selected segment takes MUI's selected tint of rail accent blue.

### Inputs / Fields
- **Style:** small outlined MUI fields on the rail: rail-raised fill, rail-field-stroke outline, 3px corners, floating label.
- **Focus:** outline shifts to rail accent blue.
- **Error:** MUI error colour with a plain-sentence helper; the departure field otherwise shows a readout of the parsed time and zone as its helper.

### Trip summary
Once a plan is showing, the form collapses to two lines: "Dallas, TX to Denver, CO" in 600 weight, then departure, load and interval in 13px rail soft ("every 25 mi" is the interval the server actually used, which can be wider than the one asked for). "Edit trip" reopens the form with the same values.

### Status and warnings
- **Idle:** a rail-soft note explaining what a plan contains.
- **Loading:** "Planning routes…" at title size over a 3px square-ended progress bar on a rail-rule track, and a note. After 6 seconds the note says the free host may be waking, so a cold start reads as expected, not broken.
- **Error:** "Couldn't plan this trip" with the API's message as a warn-amber note with the warning icon, announced as an alert.
- **Warnings:** under the recommendation's reason, one warn-amber note per plan warning (fewer than three routes, an unrated route, a widened interval).

### Route chip
A 22px square, 2px corners, white 700 13px route letter; idle-slate when unselected, route blue when selected. The same letter appears as the map route tag (white square, 1.5px outline) and the truck marker (circle), so A, B and C are one identity across views.

### Route timetable
- **Style:** a collapsed, ruled table in the figure font: grouped "Miles at" header over No Travel / Severe / High, then Time, Miles and Avg, right-aligned; 1px rail-rule row lines.
- **State:** rows are focusable and selectable; hover takes rail-raised, selected takes rail-selected, focus shows a 2px rail-accent outline inset. An unrated route replaces its risk cells with the hatched swatch and "Unrated: forecast gap".

### Risk badge
Swatch plus word, always. A 9–11px swatch with 2px corners, 6px gap, 600-weight label at 13–14px. The checkpoint table may append a quiet "+load" note when the load raised the wind level.

### Map legend
A white panel, 1px hairline border, 3px corners, bottom-left over the map: all five levels plus Unrated, then a switch for forecast shading labelled with the current hour.

### Train graph (signature)
A time–distance chart: hours 0–48 across, miles up. Hour gridlines every hour, stronger every six; mile lines every 100 or 200. The selected route's forecast risk is a crisp-edged field behind the lines at 0.26 opacity, Low and missing left clear. Unselected routes are muted, the selected one route blue and on top. A slate-ink cursor line carries a "+6 h · Sat 20:30" label; truck dots sit on each line with a white 2px ring. Pointer-drag on the chart scrubs the hour.

### Readout
Beside the graph: the clock, zone and offset, then one ruled row per route with its chip, "Mile N of M", a small risk badge and wind and snow in the figure font. Each row selects its route.

### Checkpoint popup
White, 3px corners, 12–14px padding, popup lift. Heading "Route A · mile 300", arrival with hour offset, risk badge, a sentence naming what set the level, a definition list of wind, gusts, rain and snow, and the forecast hour used. On mobile the same content sits in a bordered panel across the bottom of the map (12px side insets, 1px hairline border, no shadow) or inline under its row in the checkpoint table.

## Do's and Don'ts

### Do:
- **Do** keep the selected route as the only route in route blue, everywhere it appears.
- **Do** pair every risk colour with its word and use the hatched swatch for Unrated.
- **Do** set compared numbers in Barlow Semi Condensed, tabular and right-aligned.
- **Do** separate shell regions with 1px rules (hairline-rule on light, rail-rule on slate).
- **Do** insert new map layers below the basemap's first symbol layer.
- **Do** drive any new time-dependent view from the shared hour, and honour reduced motion (map fit duration drops to 0).

### Don't:
- **Don't** give unselected routes their own hues; they are muted slate.
- **Don't** draw Unrated as a flat sixth colour or fold a missing forecast into Low.
- **Don't** put shadows on the rail, the strip, tables or the legend; lift only map-floating objects.
- **Don't** round corners past 3px, except the circular truck marker.
- **Don't** uppercase or letter-space buttons and labels.
- **Don't** add decorative motion; the only timed motion is Play's one-hour step and the map's fit to a new plan.
