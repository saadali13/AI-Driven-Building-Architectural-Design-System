# Upgrade, 27 December 2026

## What was wrong and what changed
| Area | Cause | Now |
|---|---|---|
| House too high | The by-law **maximum** plinth was used as the height | 6 in above the road; higher only where the authority's rules set a minimum (DHA Lahore: 1 ft 6 in) |
| Door open onto nothing | The 3D ignored the plan's own mumty door; no slab over the rear terrace | Door only where there is roof to step on, slab over the terrace, outside doors closed |
| Same design each time | The solver always returned its first answer, the front its first version | Options are different checked plans; the one chosen is the one built; a user's earlier designs are avoided |
| Interview | Fixed list of questions | The next question comes from the answers; figures come only from the rules and the brief |
| Front elevation | Flat 2D drawing | Straight-on view of the same 3D model, with levels, widths and a person for scale. The DXF elevation stays a line drawing |
| Tank, mumty | Tank placed by a fixed offset | Tank on the mumty, or on a steel stand under tiled roofs, reached by a metal spiral stair |
| Cars, Spanish house | - | Ten car paints; arcade porch, tiled eaves on all sides, cream walls |
| Pages | - | New landing page (3D house follows the scroll), result page, layout picker, login, signup and password reset; new colours |
| Security | Pages served by Caddy had no security headers | CSP, HSTS, frame and referrer rules, private files hidden, containers with fewer rights, limits on heavy requests |
| Memory | - | One design peaks at 2.2 GB (3.5 GB before) |

## Checks
- Frontend: type check and build pass, 114 of 114 tests pass.
- Python: 119 test files run. No failure that the previous version does not also have. One old test expected a 2 ft plinth and
  was changed to 6 in. Remaining failures are older (missing RAG index, old fixtures, style count).
- Overflow check at 390 and 820 px: public, homeowner, architect and contractor pages. None found. Admin pages were not checked.
- The built site was run behind Caddy with the live configuration: landing, interview, layouts, a full design and the 3D view work.
- `npm audit`: 0. `pip-audit`: Pillow CVE-2026-137940, no fixed version listed at the time.

## Open points
1. Password reset emails need the SMTP lines in the server `.env`. Sending a real email was not tested.
2. Car models: licence for commercial use not confirmed (`frontend-v2/public/models/cars/README.md`).
3. A 6 in plinth can let in road water where the road is raised later. The architect should confirm the level on site.
4. The spiral stair is in the 3D and the elevations, not yet on the 2D roof plan.
5. Submission drawings still need a PCATP architect's and an engineer's stamp.
6. Turnstile (bot check) keys are empty, so the bot check is off.
