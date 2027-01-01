# Upgrade, 27 December 2026, round 3

## Done
| Area | Change |
|---|---|
| Floor plans | New bedroom-wing plan family beside the band and courtyard plans. Three options have three shapes where the plot allows it. 15 of 15 sample interviews end in a valid house (5 of 15 before). |
| Interview | New page. Asks plot, real shape, society and phase, family, floors, bedrooms, cars, motorbikes, open space, house size, stairs, kitchen, garden, style, budget. Tries the plan before writing the brief. |
| Layout options | Not shown with the requirements. Shown when a new layout is asked for (New design, or typed in Edit design). |
| Society rules | Switching society keeps the plan when the rules are the same or still met; otherwise it says what breaks and asks. CDA and Bahria sizes that used general defaults now use their own table rows. |
| Custom sites | Larger own setbacks, small house on a large plot, single storey with any number of rooms, uneven four-sided and L-shaped plots. |
| Rules search (RAG) | Right clause in the first five: 42% before, 84% now, on the project's own benchmark. Six wrong ids in that benchmark were corrected; with them corrected the old search would score about 63%. |
| Fronts and 3D | New front elements per style, Spanish loggia and closed tile edge, stair types, full railings, glazed balcony doors, new SUV, coupe and motorbike, new indoor furniture, better clouds. |
| Cost | Named builders' published rates with date and link, verified contractors' listed rates, and our own count. |
| Emails | 25 templates, sent for account, security, messages, sharing, bids, quotations, milestones, payments, verification and complaints. Real on/off switches in Settings. Setup scripts for laptop and server. |
| Speed | About 10 to 16 seconds per design on a 2-core test machine (about 18 before, without the browser running beside it). |
| Pictures | Gallery, style, feature, sign-in and README pictures made again with the new engine. |

## Tests
Website: 116 of 116 pass. Python: 845 pass; the failures left are the same ones as before this work (missing index files and
old fixtures), listed in `docs/handoff/2026-12-27_upgrade-round-03.tests.txt`.

## Open
- Diagonal walls are not possible.
- Licences of the car and motorbike models are not verified.
- The CDA and Bahria rows of the rules table should be compared with the printed documents by a person.
- No builder in Faisalabad, Multan, Peshawar, Quetta, Sialkot or Gujranwala was found with a dated rate of their own.
- Drawings need a licensed architect's and an engineer's stamp.
