# Brand palette, landing page and dashboard charts

## Palette and type
Colours: forest `#283618`, olive `#606C38`, cream `#FEFAE0`, tan `#DDA15E` and ember `#BC6C25`. Light (cream) is now the default theme; dark uses a deep forest background with tan actions.

Contrast was measured before use:
- Forest on cream (12.2:1) and olive on cream (5.4:1) carry text.
- Ember is 3.8:1 on cream, so it is used only for graphics, focus rings and large display numerals. Small ember-toned text uses `#8F4F17` (6.1:1).

Fonts are bundled through Fontsource, so the app stays offline-capable: Bricolage Grotesque for headings and numbers, and Atkinson Hyperlegible for body text, chosen for readability. Numbers use Bricolage because Atkinson's slashed zero is noisy at display sizes.

## Landing page
- `/` (signed out) is the landing page; `/login` is sign-in; other private paths redirect to `/login`.
- The hero is a scripted example of one interview turn: the question types out, a voice waveform answers, rubric bars fill. It plays once, has a Replay button and shows its final state under reduced motion.
- No invented statistics or testimonials. Every claim describes current behaviour.

## Dashboard
Recharts 3 draws:
- score by session (answer-weighted average per scored session);
- skill averages;
- sessions per week for 8 weeks.

Each chart:
- renders only with real data and otherwise shows an empty state;
- is lazy-loaded (the chart chunk is about 133 KB gzipped and is not part of the landing page);
- is coloured by CSS variables, so it follows the theme;
- has a text summary and a screen-reader data table, with Recharts' own keyboard layer off to avoid hidden tab stops.

A "Get ready" checklist (role, resume, finished interview, scored report) replaces the next-step card until all four are done; after that, the card also lists repeatedly missed concepts.

## Verification
- Frontend: lint, typecheck, 20 Vitest tests and build passed.
- axe-core: 0 violations on `/`, `/login` and the dashboard (with data and empty) in both themes.
- Playwright journey: 2/2 on the real API and PostgreSQL.
- Screenshots were reviewed at 1366 px and 390 px.

## Update (2026-12-16): palette replaced

The forest/olive/cream palette was replaced with ink teal `#0B2E33`, sea `#2F7D80`, mist `#F1F7F6`, amber `#F2A93B` and ember `#D9822B`. Teal carries structure and the interview stage; amber marks live states, highlights, focus and the dark-mode accent. Re-checked with axe-core (WCAG 2.1 AA) in light and dark: 0 violations.
