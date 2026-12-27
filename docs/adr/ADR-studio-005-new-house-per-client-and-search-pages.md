# ADR studio-005: a new house for each client, and pages a search engine can read

Date: 27 December 2026. Status: accepted.

## Context
The engine is deterministic, so two clients with the same brief got exactly the same house. A client who asked several times got
a plan 90% like an earlier one, because "new" only meant "not identical". On Google the site had one page with no readable
text, no icon file, no sitemap, and every address (also wrong ones) answered with the home page.

## Decision
1. `variety.choose_new` compares a finished plan with the plans this client has, and with those other clients got for the same plot
   size, storeys and bedrooms. If it is more than 60% alike it tries other checked plans. A mirrored plan counts as the same.
   A plan that misses more of the brief, or has a blank street face, is never taken for being different.
2. Only room names, places and sizes are kept for this (`output/variety`), with owners as hashes.
3. When a small plot has run out of clearly different plans, the design says so.
4. The website build writes one HTML file per public page and `app.html`, marked `noindex`, for everything else. No new packages.
5. Facts on the house-size, cost and setback pages are generated (`scripts/build_search_pages.py`). Only rules matched word for word in
   the authority's document are printed; CDA, RDA and Bahria rows are left out until a person has checked them.
6. The logo is one shape (`BrandMark.tsx`, `public/favicon.svg`): an A like a gable, with the door swing of a floor plan.

## Consequences
The same brief no longer gives a repeatable result for signed-in clients. Tests that need that call the solver directly.
