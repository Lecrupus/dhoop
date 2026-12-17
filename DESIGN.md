---
name: Dhoop
description: An inland letter to Papa, stamped with the hour it is safe to go out.
colors:
  stock: "#c9d9e8"
  stock-deep: "#b4c8dc"
  stock-hi: "#dce7f1"
  ink: "#18294d"
  ink-2: "#364b70"
  paper: "#fdfcf8"
  rule: "#cfdbe8"
  line: "#8ea6c2"
  line-paper: "#b9c9db"
  stamp: "#e47c1c"
  stamp-deep: "#b85d0c"
  postmark: "#4a3b72"
  go: "#1f6b37"
  go-soft: "#dcefe1"
  wait: "#8f4d00"
  wait-soft: "#fbe6c6"
  stop: "#a8231b"
  stop-soft: "#f8dbd7"
typography:
  display:
    fontFamily: "Kalam, Mukta, Nirmala UI, cursive"
    fontSize: "clamp(2.1rem, 1.4rem + 3vw, 3.5rem)"
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: "-0.01em"
  headline:
    fontFamily: "Kalam, Mukta, Nirmala UI, cursive"
    fontSize: "clamp(1.9rem, 1.5rem + 1.8vw, 2.7rem)"
    fontWeight: 700
    lineHeight: 1.15
  title:
    fontFamily: "Kalam, Mukta, Nirmala UI, cursive"
    fontSize: "clamp(1.3rem, 1.15rem + 0.7vw, 1.6rem)"
    fontWeight: 700
    lineHeight: 1.25
  lede:
    fontFamily: "Mukta, Nirmala UI, system-ui, sans-serif"
    fontSize: "clamp(1.3rem, 1.15rem + 0.7vw, 1.6rem)"
    fontWeight: 400
    lineHeight: 1.45
  body:
    fontFamily: "Mukta, Nirmala UI, system-ui, sans-serif"
    fontSize: "clamp(0.95rem, 0.92rem + 0.15vw, 1.02rem)"
    fontWeight: 400
    lineHeight: 1.6
  label:
    fontFamily: "Mukta, Nirmala UI, system-ui, sans-serif"
    fontSize: "0.86rem"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "0.02em"
  numeral:
    fontFamily: "Mukta, Nirmala UI, system-ui, sans-serif"
    fontSize: "2rem"
    fontWeight: 800
    lineHeight: 1.1
    fontFeature: "tnum"
rounded:
  unit: "4px"
  card: "6px"
spacing:
  s-1: "0.5rem"
  s-2: "0.75rem"
  s-3: "1rem"
  s-4: "1.5rem"
  s-5: "2.25rem"
  s-6: "3.5rem"
components:
  button:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.unit}"
    padding: "0.6rem 1.1rem"
    height: "48px"
  button-hover:
    backgroundColor: "{colors.stock-hi}"
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    rounded: "{rounded.unit}"
    padding: "0.6rem 1.1rem"
    height: "48px"
  button-ghost:
    textColor: "{colors.ink}"
    rounded: "{rounded.unit}"
    padding: "0.45rem 0.8rem"
    height: "48px"
  upload-action:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    typography: "{typography.lede}"
    rounded: "{rounded.unit}"
    padding: "0.8rem 1.2rem"
    height: "72px"
  sample-box:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.unit}"
    padding: "0.55rem 0.7rem"
    height: "76px"
  sample-box-selected:
    backgroundColor: "{colors.stock}"
  pin-input:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.unit}"
    width: "5.2rem"
    height: "56px"
  reading-box:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    typography: "{typography.numeral}"
    rounded: "{rounded.unit}"
    padding: "0.4rem 0.6rem"
  letter-card:
    backgroundColor: "{colors.stock-hi}"
    rounded: "{rounded.card}"
  answer-sheet:
    backgroundColor: "{colors.paper}"
    padding: "1.5rem 1.5rem 1rem"
  stamp:
    backgroundColor: "{colors.stamp}"
    textColor: "{colors.ink}"
    width: "150px"
  postmark:
    textColor: "{colors.postmark}"
    size: "130px"
---

# Design System: Dhoop

## Overview

**Creative North Star: "The Inland Letter"**

Every surface is a folded blue inland-letter card addressed to Papa. The page ground is the card stock itself, navy is the printed form, and the only white anywhere is the writing paper that appears once the answer is written in. One saffron postage stamp carries today's real 6 AM forecast; one violet postmark lands on the answer with the safe walk time. Nothing on the page is decoration that the letter would not have: perforations, printed header rules, keylined boxes, a stamp, a postmark, ruled lines.

Density is calm and single-column, held to a letter's width (760px). Hindi leads at letter scale in a hand face; English follows as smaller printed form text. Every box, from the PIN-style number inputs to the sample readings, the read-out numbers, the AWS flow steps and the stats, is the same keylined unit: a 1.5px stroke, a nearly square 4px corner, flat fill. Motion is reserved for the one authored moment (the postmark stamping down) and for honest feedback (numbers rising in, the forecast line drawing, the family timeline breathing on its live step).

**Key Characteristics:**
- Blue card stock ground, navy print, white paper only inside the answer.
- One warm field: the saffron stamp. One violet ink: time-stamps and the postmark.
- A single keylined unit grammar for every box and field.
- Hindi in a rounded Devanagari hand face at display and title sizes; English in a humanist sans as printed support.
- Status colours (go, wait, stop) appear only where a decision level is being stated.
- The signature: a circular violet postmark that lands on the answer with the walk hour and temperature.

## Colors

A cool, papery blue world printed in navy, with exactly one warm stamp and one violet ink.

### Primary
- **Navy Print** (ink): all primary text, rules on the headline, the filled primary and upload actions, the forecast line, the "done" pip in the family timeline. Hover on filled navy deepens to a slightly lighter navy (#24396a, used inline, not tokenised).
- **Faded Print** (ink-2): English support lines, captions, notes, footer, figcaptions. Holds 5.3:1 on the stock.

### Secondary
- **Saffron Postage** (stamp): the stamp face only, the forecast's warm area tint (14% alpha), the "now" pip ring and the dashed border of the re-check panel. **Burnt Saffron** (stamp-deep) colours the masthead sun mark.

### Tertiary
- **Postmark Violet** (postmark): the postmark ring and text, every time-stamp in the family timeline, the "usual walk" marker on the forecast, the reading progress bar, and the global focus outline.

### Neutral
- **Inland Blue** (stock): the page ground and the pressed/selected fill of a sample box.
- **Fold Blue** (stock-deep): the perforated strip at the top of the letter.
- **Raised Blue** (stock-hi): the letter card body, AWS flow steps, stats, and the hover fill of quiet buttons.
- **Writing Paper** (paper): the answer sheet, inputs, sample boxes, read-out boxes and the fill of default buttons. Never used as a page ground.
- **Ruled Line** (rule): forecast grid lines and the progress track.
- **Keyline** (line): borders of boxes on stock, dashed dividers, the masthead rule.
- **Paper Keyline** (line-paper): borders of boxes sitting on paper, the timeline spine, the answer's top and bottom edges.

### Status
- **Walk** (go / go-soft), **Wait** (wait / wait-soft), **Stop** (stop / stop-soft): the answer's level icon (soft fill, strong glyph), the "next" pill outline and text, the forecast walk marker and gain number, form errors and closed-hours labels.

### Named Rules
**The One Warm Field Rule.** Saffron is the stamp. It may tint a status that is waiting (the live timeline step, the re-check panel) but it never fills a button, a heading or a background panel.

**The Paper Is Earned Rule.** White writing paper appears inside the letter only, under the answer and in the fields the visitor writes into. The page ground stays blue.

**The Violet Means Time Rule.** Postmark violet marks when: time-stamps, the postmark, the usual-walk marker, progress, focus. It is not a second accent for emphasis.

## Typography

**Display Font:** Kalam (with Mukta, Nirmala UI, cursive)
**Body Font:** Mukta (with Nirmala UI, system-ui, sans-serif)
**Label/Mono Font:** Mukta for labels; ui-monospace / Cascadia Mono / Consolas only for rule IDs and code in the judges' trail.

**Character:** Kalam is a written hand with full Devanagari, so the letter reads as written to Papa; Mukta is a humanist Devanagari-and-Latin sans that reads as the card's printed form. Both scripts sit in the same family at each role.

### Hierarchy
- **Display** (Kalam 700, clamp 2.1rem to 3.5rem, 1.1): the salutation headline only, balanced, ruled beneath with a 1.5px keyline.
- **Headline** (Kalam 700, fs-3, 1.15): the answer's title ("धूप आने दीजिए") and the Hindi line beneath the headline.
- **Title** (Kalam 700, fs-2, 1.25): section headings below the letter and the forecast caption; the English counterpart drops to Mukta at 0.9rem on its own line.
- **Lede** (Mukta 400, fs-2, 1.45, max 34 to 36ch): the Hindi explanation under the headline and the answer's Hindi body.
- **Body** (Mukta 400, fs-0, 1.6, up to 60 to 70ch): English support, notes, table cells.
- **Label** (Mukta 600, 0.86rem, 0.02em tracking): the printed header band of the card, field labels.
- **Numeral** (Mukta 800, 2rem, 1.1, tabular figures): BP read-outs, stats, stamp temperature, sample readings (1.35rem). Every number that matters is tabular.

### Named Rules
**The Hand Writes, The Press Prints Rule.** Kalam is for what is written to Papa (headline, answer, section titles). Everything functional (buttons, labels, numbers, captions) is Mukta.

**The Hindi First Rule.** Where Hindi and English pair, Hindi takes the larger role and English follows at about 0.82em in faded print.

## Layout

A single centred column of 760px for masthead, letter and footer, with 0.75rem side gutters. The letter is one continuous card: perforated strip, printed header band, address block (salutation left, stamp right in a two-column grid), compose form, then the answer sheet and forecast strip inside the same card, and the family reply beneath a dashed rule. Sections for judges sit below the card on the bare stock.

Spacing follows a six-step scale (s-1 through s-6). Inside the card the gutter is s-4; between stacked form groups s-3; between keylined boxes in a row s-1. Grids of boxes use equal columns (three samples, three read-outs capped at 7.5rem each) or auto-fill at a 200px minimum (AWS flow) and 140px (stats).

At 560px and below, the address block regrids so the stamp (shrunk to 82px) tucks beside the "सेवा में" line and the headline spans full width beneath; card gutters drop to s-3; the postmark shrinks to 94px. Every interactive target is at least 48px tall.

## Elevation & Depth

Depth is physical and sparse: things that are paper objects cast a soft navy shadow, and everything else is flat and keylined. There is no elevation scale and no hover lift.

### Shadow Vocabulary
- **Card on the desk** (`box-shadow: 0 18px 40px -26px rgba(24,41,77,.55)`): the letter card, once.
- **Stamp stuck on** (`filter: drop-shadow(0 6px 10px rgba(24,41,77,.25))`): the stamp's perforated edge.
- **Photo clipped on** (`box-shadow: 0 6px 16px -8px rgba(24,41,77,.6)`): the uploaded photo preview with a 4px white border, rotated -2deg.
- **Selected box** (`box-shadow: inset 0 0 0 1.5px var(--ink)`): doubles the keyline of a pressed sample to 3px of navy.
- **Field focus** (`box-shadow: 0 0 0 3px rgba(74,59,114,.35)`): violet halo on number inputs.

### Named Rules
**The Only Objects Cast Shadows Rule.** A shadow means a physical thing lying on the card (the card itself, the stamp, the photo). Panels, boxes and buttons stay flat.

## Shapes

Nearly square. The keylined unit uses a 4px corner and a 1.5px stroke; the letter card uses 6px. Dashed strokes mean "not yet" or "a fold": idle AWS steps, to-do timeline pips, the re-check panel, divider rules inside the card. Round forms are reserved for things that are round in the world: the postmark (a double ring via inset shadows), timeline pips, and the stamp's scalloped perforation built from a radial-gradient edge. Slight rotations are world-native: the stamp at 2deg, the postmark settling at -9deg, the photo at -2deg. The phone mock in the family loop (26px radius, 10px navy bezel) is a depiction of a device, not a shape token.

## Components

### Buttons
Printed and plain: a keylined slip you press.
- **Shape:** keylined unit (4px corner, 1.5px navy stroke), 48px minimum height, Mukta 700 at 1rem, 22px inline SVG icon.
- **Default:** paper fill, navy text and stroke; hover to raised blue; active nudges down 1px.
- **Primary:** navy fill, white text; hover deepens to #24396a.
- **Ghost / small:** transparent fill, still keylined, 0.92rem text, 18px icon; for the Telegram link and "fix numbers".
- **Disabled / busy:** 60% opacity, progress cursor.
- **Focus:** global 3px violet outline, 3px offset.

### Upload Action (signature primary)
The one primary action on first view: a full-width navy keylined slab, 72px tall, Hindi label at lede size with a 34px camera icon and an English small line beneath; the file input covers the whole slab. Focus-within draws the violet outline.

### Voice Button
Navy, 64px tall, Hindi "सुनिए" at lede size, 28px play icon, and a five-bar white wave that animates only while audio plays.

### Sample Boxes (chips)
- **Style:** three keylined paper boxes in equal columns, tabular BP number (Mukta 800, 1.35rem), Hindi word, English small line.
- **State:** hover darkens the keyline to navy; selected fills with inland blue and doubles the navy keyline (aria-pressed).

### Cards / Containers
- **Letter card:** raised-blue fill, 1px keyline, 6px corner, the one card shadow, perforated top strip, printed header band.
- **Answer sheet:** writing-paper band across the card with paper keylines top and bottom; padded s-4.
- **Keylined tiles** (AWS flow steps, stats): raised blue fill, 1.5px keyline, 4px corner, no shadow. A lit step turns to paper with a navy keyline; an idle step turns dashed and transparent.

### Inputs / Fields
- **Style:** PIN-box inputs (5.2rem by 56px, centred Mukta 800 at 1.6rem, tabular) and selects (48px), paper fill, 1.5px keyline, 4px corner, violet caret.
- **Focus:** keyline turns navy plus a 3px violet halo.
- **Error:** keyline turns stop red; message in stop red, 600 weight, on its own line.

### Navigation
Masthead only: sun mark in burnt saffron, "धूप" in Kalam 700 at 1.7rem with "Dhoop" in tracked Mukta beside it, and one ghost button to the Telegram bot pushed right. No menu.

### Postmark (signature)
A 130px violet double ring, multiply-blended over the answer's top-right corner, carrying city, walk hour and temperature in tabular Mukta. It is invisible until a check completes, then stamps down over 520ms (rotate -16deg and scale 1.6 to -9deg and 1, blur clearing). The answer head reserves 140px on the right while it is present.

### Stamp
A 150px portrait saffron stamp with a scalloped edge and an inner white keyline, rotated 2deg, holding the sun glyph, today's real 6 AM temperature (Mukta 800, 2.1rem) and the hour and city in navy. Its figcaption names the forecast source.

### Forecast Strip
One honest single-scale SVG: ruled grid, navy temperature line that draws in over 900ms, paper dots, saffron area tint, a green band for the walk window, a dashed violet "usual walk" marker against a solid green walk marker, hatched closed hours. Followed by the warmer-walk gain in green tabular numerals.

### Family Timeline
A vertical list with a paper-keyline spine and 1.3rem round pips: done is filled navy with a white check, now is a saffron ring on wait-soft that breathes, failed is filled stop red, to-do is dashed. Time-stamps are violet tabular figures.

## Do's and Don'ts

### Do:
- **Do** build every new box as the keylined unit: 1.5px stroke in line (on stock) or line-paper (on paper), 4px corner, flat fill.
- **Do** keep the page ground inland blue and reserve writing paper for the answer and for fields the visitor writes into.
- **Do** set Hindi in Kalam for written roles and pair it with English in Mukta at about 0.82em in faded print.
- **Do** use tabular figures (Mukta 700 to 800) for every BP number, temperature and time.
- **Do** keep interactive targets at 48px minimum and keep the 3px violet focus outline.
- **Do** honour prefers-reduced-motion: animations collapse to 1ms and transitions are removed.

### Don't:
- **Don't** add a second warm colour or fill a button, heading or panel with saffron; the stamp is the only warm field.
- **Don't** use status colours (go, wait, stop) for decoration or emphasis outside a decision, error or forecast marker.
- **Don't** add shadows to panels, tiles or buttons; only paper objects (the card, the stamp, the photo) cast one.
- **Don't** add motion that is not the postmark landing or honest feedback on a real state change.
- **Don't** set buttons, labels or numbers in Kalam.
