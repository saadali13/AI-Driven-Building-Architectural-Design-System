# ADR-rules-011: Karachi, Faisalabad, three more DHAs, and one rules search

27 December 2026. Status: accepted.

**Rules.** 240 rows for SBCA Karachi, DHA Karachi, FDA Faisalabad, DHA Multan, DHA Gujranwala and DHA Quetta were read on the PDF
pages of the authorities' own websites. They have their own status, `official_page_read`: the engine builds to them like a verified
quote, but the page says "read on the authority's own website" and never "verified". The general-figures fallback for Karachi is gone.

- SBCA counts in square yards; the upper edge starts the next band. DHA Karachi's "201 to 400" leaves 200 in the band below.
- SBCA allows a second floor up to 399 sq yd against additional charges: the design says so.
- FDA's file is marked draft and DHA Gujranwala prints no covered-area percentage: both are said on the design.
- DHAs limit the first floor to a share of the ground floor. It is now measured and shown in "Rules applied".
- Not added, because no official document was found: MDA Multan, Bahria Town Karachi (uses SBCA with a note), DHA Bahawalpur, DHA City Karachi.
- LDA clause numbers were printed beside other authorities' names in the quick feasibility check. They now appear for LDA only.

**Search.** `scripts/build_rag.py` rebuilds both indexes from the rules table and the regulation text. Before, `data/rag_db` was
from November and knew 6 of the 9 authorities. Each authority and plot size also has one card with all its house rules, so a
question like "rules for 10 marla in DHA Multan" gets one whole answer. The server image runs the script, so the search always
matches the rules it is shipped with. `scripts/eval_rules_search.py` compares its answers with the engine's own rules.

**Dining.** A 10 marla house with a drawing and a dining room failed at LDA and in some DHAs: the lounge that doubles as the dining
space had no free spot, because the sofa was placed first. Now the table may take one end of the room and the sofa the other.
