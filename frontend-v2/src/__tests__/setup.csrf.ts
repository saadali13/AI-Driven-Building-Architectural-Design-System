// Website 1, Phase 2: pages normally have the archai_csrf cookie after the first request. Tests mock fetch call by
// call, so start with the cookie set instead of an extra /api/auth/csrf request.
if (typeof document !== 'undefined') document.cookie = 'archai_csrf=test-csrf-token; path=/';
