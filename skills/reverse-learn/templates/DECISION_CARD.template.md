# DC-<NN>: <Decision or Finding Title>

- **Pillar:** `<P1 | P2 | P3 | P4 | P5>`
- **Type / Severity:** `<Architectural Choice | Security Trap | Reliability Risk>` (`<High | Medium | Low>`)
- **Concept ID:** `<domain.slug>` *(spaced-review concept slug)*

## What the Code Does [C]
Describe the verified runtime behavior in 2–4 crisp lines. Place `[C]` (or `[V]`) on the **same line, table row, list item, or paragraph** as every citation.

- Trigger / Entry: `<path/to/file.ext>:L<start>-L<end>` [C]
- Core Logic / Boundary: `<path/to/file.ext>:L<start>-L<end>` [C]
- Failure / Edge Path: `<path/to/file.ext>:L<start>-L<end>` [C]

## Main Alternative
Name the most realistic competing design (1–2 sentences) and state the concrete condition under which that alternative wins over the current implementation.

## Trade-Offs & CS Pivot
- **What This Choice Buys:** `<speed, simplicity, DX, or cost advantage>`
- **What It Costs / Risks:** `<security, consistency, scaling, or maintenance risk>`
- **Core CS Viva Pivot:** `<exact DBMS / OS / Networking / Security principle an interviewer pivots to>`

## Verdict
**`<Defensible | AI Shortcut to Refactor>`** — 1–2 sentences explaining why this choice holds up (or why it should be refactored before production).

## Honest Interview Framing
Write a confident, **2-sentence spoken answer** in the *Architect & Verifier* stance (zero fake claims of manual line-by-line authorship):

> "<Sentence 1: What I designed/directed and verified in the flow.> <Sentence 2: The trade-off I accept or the concrete refactor I would make next for production.>"
