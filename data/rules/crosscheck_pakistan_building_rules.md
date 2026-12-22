# Cross-check: pakistan_building_rules.json vs verified rules table

Compared field by field against rules read from the PDFs (data/rules/rules_table.jsonl). Only LDA and DHA Lahore can be checked; the PDFs for other authorities in that JSON (RDA, Bahria, DHA Karachi, SBCA, PDA, Gulberg, DHA Gujranwala, DHA Isb/Rwp) were not provided.

| Authority | Band | Field | JSON value | Regulation | Verdict | Source |
|---|---|---|---|---|---|---|
| LDA | under 5 marla | gc | 0.8 | 80 | OK | 2.2.3 p13 |
| LDA | under 5 marla | height | 38 | 38 | OK | 2.2.3 p13 |
| LDA | under 5 marla | far | 2.4 | 2.4 | OK | 2.2.3 p13 |
| LDA | under 5 marla | storeys | 3 | 3 | OK | 2.2.3 p13 |
| LDA | under 5 marla | setback.front | 5 | 5 | OK | 2.2.1 p12 |
| LDA | under 5 marla | setback.rear | 0 | 5 | MISMATCH | 2.2.1 p12 |
| LDA | under 5 marla | parking | not mandatory | optional | OK | 2.2.3 p13 |
| LDA | 5 to <10 marla | gc | 0.75 | 75 | OK | 2.2.3 p13 |
| LDA | 5 to <10 marla | height | 38 | 38 | OK | 2.2.3 p13 |
| LDA | 5 to <10 marla | far | 2.3 | 2.3 | OK | 2.2.3 p13 |
| LDA | 5 to <10 marla | storeys | 3 | 3 | OK | 2.2.3 p13 |
| LDA | 5 to <10 marla | setback.front | 5 | 5 | OK | 2.2.1 p12 |
| LDA | 5 to <10 marla | setback.rear | 5 | 5 | OK | 2.2.1 p12 |
| LDA | 5 to <10 marla | parking | 1 car porch | optional | MISMATCH | 2.2.3 p13 |
| LDA | 10 marla to <1 kanal | gc | 0.7 | 70 | OK | 2.2.3 p13 |
| LDA | 10 marla to <1 kanal | height | 45 | 45 | OK | 2.2.3 p13 |
| LDA | 10 marla to <1 kanal | far | 2.8 | 2.8 | OK | 2.2.3 p13 |
| LDA | 10 marla to <1 kanal | storeys | 4 | 4 | OK | 2.2.3 p13 |
| LDA | 10 marla to <1 kanal | setback.front | 10 | 10 | OK | 2.2.1 p12 |
| LDA | 10 marla to <1 kanal | setback.rear | 7 | 7 | OK | 2.2.1 p12 |
| LDA | 10 marla to <1 kanal | parking | 1 car porch per storey | optional | MISMATCH | 2.2.3 p13 |
| LDA | 1 kanal to 30 marla | gc | 0.65 | 65 | OK | 2.2.3 p13 |
| LDA | 1 kanal to 30 marla | height | 45 | 45 | OK | 2.2.3 p13 |
| LDA | 1 kanal to 30 marla | far | 2.6 | 2.6 | OK | 2.2.3 p13 |
| LDA | 1 kanal to 30 marla | storeys | 4 | 4 | OK | 2.2.3 p13 |
| LDA | 1 kanal to 30 marla | parking | 1 car porch per storey | optional | MISMATCH | 2.2.3 p13 |
| LDA | 30 marla to <2 kanal | gc | 0.6 | 60 | OK | 2.2.3 p13 |
| LDA | 30 marla to <2 kanal | height | 45 | 45 | OK | 2.2.3 p13 |
| LDA | 30 marla to <2 kanal | far | 2.4 | 2.4 | OK | 2.2.3 p13 |
| LDA | 30 marla to <2 kanal | storeys | 4 | 4 | OK | 2.2.3 p13 |
| LDA | 30 marla to <2 kanal | setback.front | 10 | 10 | OK | 2.2.1 p12 |
| LDA | 30 marla to <2 kanal | setback.rear | 7 | 7 | OK | 2.2.1 p12 |
| LDA | 30 marla to <2 kanal | parking | 2 car porches per storey | optional | MISMATCH | 2.2.3 p13 |
| LDA | 2 kanal and above | gc | 0.55 | 55 | OK | 2.2.3 p13 |
| LDA | 2 kanal and above | height | 45 | 45 | OK | 2.2.3 p13 |
| LDA | 2 kanal and above | far | 2.2 | 2.2 | OK | 2.2.3 p13 |
| LDA | 2 kanal and above | storeys | 4 | 4 | OK | 2.2.3 p13 |
| LDA | 2 kanal and above | setback.front | 20 | 20 | OK | 2.2.1 p12 |
| LDA | 2 kanal and above | setback.rear | 10 | 10 | OK | 2.2.1 p12 |
| LDA | 2 kanal and above | parking | 2 car porches per storey | optional | MISMATCH | 2.2.3 p13 |

DHA Lahore (JSON cites the 2014 regulations; 2026 regulations are in force):

| Band | Field | JSON value | 2026 regulation | Verdict |
|---|---|---|---|---|
| 5 marla | setback.front | 5 | 5 | OK |
| 5 marla | setback.rear | 3 | 3 | OK |
| 5 marla | setback.side_left | 3 | 3 | OK |
| 5 marla | setback.side_right | 3 | not required (table lists one side only) | MISMATCH |
| 7 marla | setback.front | 7 | 7 | OK |
| 7 marla | setback.rear | 3 | 3 | OK |
| 7 marla | setback.side_left | 3 | 3 | OK |
| 7 marla | setback.side_right | 3 | not required (table lists one side only) | MISMATCH |
| 8 marla | setback.front | 8 | 8 | OK |
| 8 marla | setback.rear | 4 | 4 | OK |
| 8 marla | setback.side_left | 4 | 4 | OK |
| 8 marla | setback.side_right | 4 | not required (table lists one side only) | MISMATCH |
| 10 marla | setback.front | 10.75 | 10.75 | OK |
| 10 marla | setback.rear | 5.375 | 5.375 | OK |
| 10 marla | setback.side_left | 5.375 | 5.375 | OK |
| 10 marla | setback.side_right | 5.375 | not required (table lists one side only) | MISMATCH |
| 1 kanal | setback.front | 15.75 | 15.75 | OK |
| 1 kanal | setback.rear | 5.375 | 5.375 | OK |
| 1 kanal | setback.side_left | 5.375 | 5.375 | OK |
| 1 kanal | setback.side_right | 5.375 | 5.375 | OK |

Other notes:
- DHA `living_room.ceiling_max: 12` - not found; the 2026 regulation sets max ground/first floor height 18 ft (cl. 32(b)).
- DHA `max_height_2014: 35` - not checked (2014 superseded); 2026 max is 39 ft (cl. 23(a)).
- CDA bands in the JSON (30x60: front 6, rear 8, GC 60%, FAR 1.2, 2 storeys) match the **1993** Schedule-A (superseded), not the 2020 regulations, whose Schedule-1 is not in the downloaded PDFs.
- The 22 old D2 rows written from memory were wrong for LDA (e.g. 60% coverage for 5 marla; the regulation says 80% <5 marla, 75% for 5-<10 marla). They are moved to synthetic_unverified/.