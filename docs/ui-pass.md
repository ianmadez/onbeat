# UI and UX pass (Phase 1.5)

Use the `frontend-design` skill. **Elevate, don't redesign:** keep the wizard flow (`Wizard/OnbeatWizard.tsx`), its steps and the existing components and Tailwind 4 setup.

## Scope
- **Hierarchy and spacing:** one clear primary action per step, a consistent spacing scale, fewer competing mono labels.
- **States:** every async step (upload, analyze, render) gets loading, progress, empty and error states written in plain English ("Reading your lyrics… about a minute on most laptops").
- **Preview:** the style step shows the real font and the lyric preset animating on a 9:16 frame (ties into [lyrics-style.md](lyrics-style.md)).
- **Motion:** small, purposeful transitions between steps. Respect `prefers-reduced-motion`.
- **Accessibility:** focus rings, keyboard flow through the wizard, contrast on the dark theme.
- **Copy for non-coders:** no jargon (BPM, ASS, transcode) in the main flow.
- **Width:** works at laptop sizes down to 1280 px, and doesn't break at 390 px.
- **Footage fit:** a "Fill / Fit with blur" toggle per clip (needs a `Clip` field across all three schema files and a filter_builder branch).

## Done when
Ian's visual walk passes, `npm run build` is clean, and no flow or API contract changed except the footage-fit toggle.
