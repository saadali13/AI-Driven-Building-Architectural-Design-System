# ADR-studio-008: the review page asks the engine, and one list for plots and cities

Date: 27 December 2026. Status: accepted.

**Problem.** The tester's report showed briefs that passed the review and failed after "Approve", using up one of the
day's designs. Plot sizes and authorities were written in five places and disagreed.

**Decisions**
1. The review page sends the brief to `POST /api/brief/fit`, which runs the real solver once
   (`architect_interview.check_fit`). If it does not fit, the page shows changes that the solver tried and that work, and
   one press writes the change into the brief. The result is kept, so generating the same brief does not solve it twice.
2. A run that ends without drawings gives the design back to the day's count (`accounts.give_back_design`).
3. No authority, no approval. Authorities without a document in `data/rules/rules_table.csv` (Karachi, Peshawar, Quetta,
   DHA Karachi) can be chosen, and the page says their setbacks are general figures to confirm.
4. `REFERENCE_PLOT_PRESETS` (units.ts) is the only plot list on the website and equals the server's; a test compares them.
   12 marla is 40x68 (35x70 is 10.9 marla).
5. Templates are data that must build: a test solves every brief, and `scripts/build_templates.py` draws the missing ones
   on the server after each update. Areas and costs on the cards come from those drawings.
6. Single storey: a bedroom may stand in the middle of a house between two neighbours when it has its own air-well
   (at least 25 sq ft, LDA Clause 5.3.3), and on a short porch the car stands beside the entrance door.
