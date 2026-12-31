# Minimal frontend

React + Vite + TypeScript; use accessible native controls, responsive layout and a distinct original creator analytics UI. Do not copy Sparkonomy's interface.

## Screens
1. Discovery: search input, language/topic/format filters, results with rank, factual title, evidence snippet and provenance; no invented percentage.
2. Creator detail: observed topics, languages/formats, evidence sources, observed dates, unknowns, data mode and permission status.
3. Jobs: ingestion trigger (protected), status, count breakdown and error reasons; poll with backoff until terminal status, stop on unmount.
4. Evaluation: actual run timestamp, corpus size, model mode, benchmark comparison, metrics and limitations; show "Not evaluated" if no run.

## UX rules
- Label synthetic records and fixture mode prominently, including evidence pages.
- Search supports loading, empty, failure, retry and partial/fallback states.
- When denied or revoked, refresh results; never retain visible denied evidence.
- Use readable typography, keyboard navigation, labelled controls, contrast, and no unnecessary visual widgets.
- Do not store admin API keys in browser localStorage or the public bundle.
- Minimal deployable alternative: static discovery UI plus protected API documentation for administration.

## Acceptance
Search sends correct structured filters and renders only API-supplied evidence; error and zero-results states are distinguishable; no fabricated metrics; production build passes; test with narrow viewport and keyboard.
