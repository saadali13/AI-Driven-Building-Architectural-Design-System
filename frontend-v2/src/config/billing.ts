/**
 * Plans and payments switch. Off (default): no pricing, billing pages or upgrade dialogs; the server gives every
 * account all exports. Turn on for a paid launch: build with VITE_BILLING_ENABLED=1 and set ARCHAI_BILLING_ENABLED=1
 * on the server. The billing pages and pricing code stay in the project, unused while this is off.
 */
export const BILLING_ENABLED = import.meta.env.VITE_BILLING_ENABLED === '1';
