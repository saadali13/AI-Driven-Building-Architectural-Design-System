# Round 8 report (27 Dec 2026): finished-design page and 3D tour

| Asked | Done |
|---|---|
| Floor plans first, then front elevation, then 3D | Three large tabs in that order; plans open in the full plan viewer |
| Buttons not working | See below |
| Professional 3D tour | New guided tour with street view, every room, stairs, roof and an aerial end; pause, next, previous, speed, full screen |

## Buttons that were broken
- Plan toolbar: PNG / Print and Comments were cut off at the right edge; "100%" did the same as "Fit page" (removed)
- Quality: the house came back with other floors showing and walking stopped working
- Floor buttons while walking: pressing the floor you were on did nothing
- "See each clause" opened the plan, not the rules
- "New Design" in the menu did nothing while a finished design was open
- Refreshing the page lost the finished design; the day's count in the header stayed old
- Save image and GLB said nothing when they failed

## Also fixed
- Large houses: a rounding hair between two rooms was drawn as two outside walls and closed the door between them
- The room light no longer follows the visitor like a torch; 3D stops drawing while another tab is open

Checked: tour route on 52 house models (every living room, bedroom and kitchen reached), desktop and phone screens.
Tests: `house_tour.test.ts`. The tour itself was watched on a computer without a graphics card, so its smoothness on a real
one is still to be seen.
