# ADR-studio-011: Builders' rates, one-step price approval, street view

Date: 1 January 2027. Status: accepted.

## Context
Building prices change every week. Clients need the rates of real builders beside our own count, and a way for
contractors to correct our prices. While testing this, a fault was found: approving a price sent for Karachi was written
over the Lahore row it had been compared with, so Lahore lost its price. The street view of the 3D model showed the house
alone on open land.

## Decision
1. `data/costs/builder_rates.csv` holds rates that named builders print on their own websites, with office address, link,
   page date and the day it was read. The server opens every page once a day. A figure that is gone is marked, and the figures
   found near the same words are put before an administrator. The site never changes a rate by itself.
2. A verified contractor proposes a price for an item and a city. Approving it puts it in use at once (before: approve, then
   apply). An approved price is a row of its own (item + city), used first in that city only, and can be taken out of use.
   The sourced website rows are never overwritten.
3. A saved design is priced again from its own measured quantities when a price was approved after it was made. The saved file
   is not changed; the old total is shown.
4. The 3D street view has neighbour houses, lights, kerb, footpath and trees (`streetScene.ts`). They are scenery, are the same
   for every design, and show only in the street view and the walk.

## Consequences
- Cities without a builder who prints a dated rate (Quetta, Sialkot, Gujranwala) stay empty with the status needs_source.
- The daily check needs outside web access on the server. Set `ARCHAI_BUILDER_CHECK=0` to turn it off.
