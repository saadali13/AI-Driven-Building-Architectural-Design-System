# Task R9a Report — Marketplace & Messages Verification

## Checks & Fixes Applied
- **Admin Feature Flags Verified**: Confirmed `store/settings.py` defaults `feature_marketplace` and `feature_messaging` to `True`, and `GET /api/config/public` returned `feature_marketplace=True, feature_messaging=True`.
- **Frontend Error vs Feature-Off Handling**:
  - `frontend-v2/src/features/community/MarketplacePage.tsx`:
    - Added `loadError` state and `<ErrorBanner>` with `Try again` so non-feature API failures show the real error message instead of an empty state.
    - Updated the feature-off message (`publicConfig?.feature_marketplace === false || featureClosed`) to `"Marketplace is switched off by the site admin."`.
  - `frontend-v2/src/features/community/MessagesPage.tsx`:
    - Added `loadError` state and `<ErrorBanner>` with `Try again` so non-feature API failures show the real error message.
    - Updated the feature-off message (`publicConfig?.feature_messaging === false || featureClosed`) to `"Messaging is switched off by the site admin."`.
  - `frontend-v2/src/features/community/MyListingsPage.tsx`:
    - Added `loadError` + `featureClosed` handling with `<ErrorBanner>` and `"Marketplace is switched off by the site admin."` when disabled.

## Two-Account End-to-End Flow (Temporary Local SQLite)
1. **Verified Architect (`tariq.architect@studio.pk`)**: Signed in, opened `/app/architect/listings`, created `"Tariq Residential Studio"` (`POST /api/marketplace/listing/save` -> 200), approved listing status to `live`.
2. **Homeowner (`ayesha.khan@home.pk`)**: Opened `/app/homeowner/marketplace`, opened `"Tariq Residential Studio"`, sent `"Hello Tariq, please see my attached plot sketch."` with a PNG image (`POST /api/messages/send` -> 200, attachment served via `GET /api/messages/attachment/file` -> 200).
3. **Architect Reply**: Opened `/app/architect/messages`, viewed Ayesha Khan's message and image, and replied `"Received your sketch, I will review the setbacks today."` with a PNG image (`200`).
4. **Homeowner Review**: Reloaded listing dialog (after architect reply unlocked reviews) and published a 5.0-star review (`"Very responsive architect with clear LDA setback guidance."`).

## Commands Run & Test Results
- `npm --prefix frontend-v2 run build` (`tsc -b && vite build`): **passed** (exit 0).
- `npm --prefix frontend-v2 run lint` (`oxlint`): **passed** (0 errors, 74 pre-existing warnings).
- `npm --prefix frontend-v2 test -- --pool=threads` (unsandboxed): **passed** (15 test files, 48 tests, exit 0).
- `python "...\scratch\take_r9a_shots.py"`: **passed** (exit 0).

## Screenshots (`docs/handoff/r9a/`)
- `architect_listing.png` — Verified architect's `"Tariq Residential Studio"` listing saved.
- `homeowner_message_with_image.png` — Homeowner message + PNG image sent from Marketplace profile dialog.
- `architect_messages_reply.png` — Architect inbox showing homeowner's message/image and architect's reply + image.
- `homeowner_review.png` — Homeowner's published 5.0-star review + `Seen` message receipt.

## Known Gaps / Decisions Needed
- None. No commit was made per instructions.
