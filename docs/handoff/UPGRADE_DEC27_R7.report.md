# Round 7 report (27 Dec 2026): bug report and single-storey houses

All 26 issues of ArchiCraft_Bug_Report.docx are fixed. Tests: `tests/test_bug_report_dec27.py`, `bug_report_dec27.test.tsx`.

| # | Fix |
|---|---|
| 1 | Typing no longer triggers a second render per letter; no lost letters at any speed |
| 2 | One authority list everywhere; the review replaces the city instead of adding a second one |
| 3 | 4 cars: "3 under the porch, 1 on the driveway" is said, not hidden |
| 4 | Approve stays closed until an authority is chosen |
| 5 | The real engine checks the brief on the review page and offers changes that work; no design, no quota used |
| 6 | Guided form shows the error and stops at impossible sizes and counts |
| 7 | Dates in Design History |
| 8 | Templates are built on the server by deploy/update.sh |
| 9 | Pop-ups open on the page, not inside the card |
| 10, 11 | Real storeys, one name and one style on every page |
| 12, 13 | One suggestions box; no option may drop a room; main button always visible; Clear clears it |
| 14 | Review lists the rooms in plain words |
| 15 | Plot sketch says that a city is needed |
| 16 | Same menu on every page |
| 17, 22, 24 | One plot list; switching a custom size to a standard one replaces the whole phrase; filter has every size |
| 18 | Ten templates whose briefs really build; areas measured, invented features removed |
| 19 | Interview asks again when an answer is noise (then moves on) |
| 20 | Badge counts rules met |
| 21 | Card buttons wrap |
| 23, 26 | Internal words and wrong help text removed |
| 25 | Own browser title for each page |

## Also found and fixed
- Single-storey fronts in some styles fell back to the old elevation drawing
- "drawing room, kitchen, attached baths" was read as a bath for the drawing room and forced a powder room
- 12 marla pictures and page rebuilt for 40x68

## Single storey, tried on 3 marla to 2 kanal (LDA, DHA, CDA, Bahria, Karachi)
New: 3 marla 1 bed, 5 marla 2 beds + porch, 8 marla 3 beds + drawing, 12 marla 4 beds + drawing, 2 kanal 6 beds.
Still answered with tested changes instead of a plan: 3 marla with a car porch, 5 marla with 3 beds or with drawing + porch
+ 2 beds, 7 marla with 3 beds + drawing, 10 marla with 4 beds + drawing.

## Not covered
Karachi, Peshawar and Quetta byelaw documents (needs_source). The tester did not cover sign-up, uploads, architect and
contractor pages; those have only the automated tests.
