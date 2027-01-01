/** Title and description of every public page: used in the browser, in the built HTML files and in the sitemap. */
import facts from './facts.json';

export const SITE_URL = 'https://archicraft.site';
export const SITE_NAME = 'ArchiCraft AI';

export interface PageMeta {
  path: string;
  title: string;
  description: string;
  /** Picture for shared links; the default is /og.jpg. */
  image?: string;
  /** false: search engines are asked to leave the page out. */
  index?: boolean;
}

/** Houses with a page of their own that is not a plot size. */
export const SPECIAL: Record<string, string> = { '10mc': '/corner-house-design', '10ms': '/single-storey-house-design' };

export type House = (typeof facts.houses)[number];
export const HOUSES: House[] = facts.houses;
/** Rs 70 lakh, Rs 1.40 crore */
export const crore = (n: number) => (n < 9_950_000 ? `Rs ${Math.round(n / 100_000)} lakh` : `Rs ${(n / 10_000_000).toFixed(2)} crore`);

/** One page per plot size that has a real, finished design in the gallery. */
export const SIZE_PAGES = [
  { slug: '3-marla', plot: '3 Marla', keys: ['3m'] },
  { slug: '5-marla', plot: '5 Marla', keys: ['5m'] },
  { slug: '7-marla', plot: '7 Marla', keys: ['7m'] },
  { slug: '8-marla', plot: '8 Marla', keys: ['8m'] },
  { slug: '10-marla', plot: '10 Marla', keys: ['10m'] },
  { slug: '12-marla', plot: '12 Marla', keys: ['12m'] },
  { slug: '1-kanal', plot: '1 Kanal', keys: ['1k', '1kc'] },
  { slug: '2-kanal', plot: '2 Kanal', keys: ['2k'] },
].map((p) => ({ ...p, path: `/house-design/${p.slug}`, houses: p.keys.map((k) => HOUSES.find((h) => h.key === k)!) }));

const sizeMeta: PageMeta[] = SIZE_PAGES.map(({ path, plot, houses: [h] }) => ({
  path,
  title: `${plot} House Design ${h.w}x${h.l}: Plan, Elevation, Cost`,
  description: `${plot} house design on a ${h.w} x ${h.l} ft plot: floor plan (naksha) with room sizes, front elevation, 3D view, setbacks, and an estimate of ${crore(h.cost.total)}.`,
  image: `/gallery/${h.key}/3d_front_right.webp`,
}));

export const PUBLIC_PAGES: PageMeta[] = [
  { path: '/', title: 'House Design & Naksha for Pakistan | ArchiCraft AI', description: 'Make a house design for your plot in Pakistan: floor plan (naksha), front elevation, 3D view and construction cost in PKR, checked against LDA, CDA, DHA and Bahria Town setbacks.' },
  { path: '/house-design', title: 'House Designs in Pakistan: 3 Marla to 2 Kanal', description: 'House designs for 3, 5, 7, 8, 10 and 12 Marla, 1 Kanal and 2 Kanal plots, each with floor plans, front elevation, 3D view, room sizes and a cost estimate.' },
  ...sizeMeta,
  { path: '/house-map', title: 'House Map Online: AI Floor Plan Generator for Pakistan', description: 'Make a house map for your plot online. Write the plot size and rooms and get a floor plan with room sizes. See 3, 5, 7, 10 Marla and 1 Kanal house maps.' },
  { path: '/3d-house-design', title: '3D House Design in Pakistan: 3 Marla to 2 Kanal', description: '3D house designs for Pakistani plots from two corners of the street, each built from its own floor plan, with porch, roof, stairs and boundary wall.', image: '/gallery/2k/3d_front_right.webp' },
  { path: '/corner-house-design', title: 'Corner Plot House Design 35x65: Plan and Elevation', description: 'A 10 Marla corner house design with the link road on one side: floor plan with room sizes, front elevation, 3D view, setbacks and cost.', image: '/gallery/10mc/3d_front_right.webp' },
  { path: '/single-storey-house-design', title: 'Single Storey House Design 35x65: Plan, 3D, Cost', description: 'A single storey 10 Marla house design with 2 bedrooms: floor plan with room sizes, front elevation, 3D view and a construction cost estimate.', image: '/gallery/10ms/3d_front_right.webp' },
  { path: '/front-elevation-design', title: 'Front Elevation Design for Houses in Pakistan', description: 'House front elevation designs in modern, Spanish, classical, brick and tropical styles, each drawn from a real floor plan for a Pakistani plot.' },
  { path: '/house-construction-cost', title: 'House Construction Cost in Pakistan by Marla', description: 'What a 3 Marla to 2 Kanal house costs to build in Pakistan: estimates from real plans, and grey structure and turnkey rates per sq ft printed by named builders.' },
  { path: '/building-bylaws', title: 'House Setback Rules in Pakistan: LDA, DHA, SBCA, PDA', description: 'Front, rear and side setbacks, covered area and height for houses in Lahore, Karachi, Faisalabad, Peshawar, Quetta and DHA, with the clause and page of each rule.' },
  { path: '/ghar-ka-naksha', title: 'Ghar ka Naksha Online Banayein | ArchiCraft AI', description: 'Apne plot ka size likhein aur ghar ka naksha, front elevation, 3D aur kharcha dekhein. 5 marla, 10 marla aur 1 kanal ke naksha samples room sizes ke sath.' },
  { path: '/features', title: 'Features: Floor Plans, 3D, Elevation, Cost | ArchiCraft AI', description: '2D floor plans, 3D house view, front elevation, bill of quantities and DXF drawings for Pakistani plots.' },
  { path: '/how-it-works', title: 'How It Works | ArchiCraft AI', description: 'Give your plot size, society and rooms. See the plan, the elevation, the 3D house and the cost, with the setback rule it was checked against.' },
  { path: '/gallery', title: 'House Design Gallery: Plans, 3D, Elevations | ArchiCraft AI', description: 'Finished house designs for 3 Marla to 2 Kanal plots with floor plans, front elevations and 3D views.' },
  { path: '/templates', title: 'House Plan Templates for Pakistani Plots | ArchiCraft AI', description: 'Start your house plan from a common Pakistani plot size and change it to fit your family.' },
  { path: '/professionals', title: 'For Architects and Contractors | ArchiCraft AI', description: 'Architects and contractors can get verified, review homeowners’ designs, and send quotations on ArchiCraft AI.' },
  { path: '/marketplace', title: 'Find Architects and Contractors in Pakistan | ArchiCraft AI', description: 'Find verified architects and contractors in Pakistan and share your house design with them.' },
  { path: '/about', title: 'About ArchiCraft AI', description: 'ArchiCraft AI helps families in Pakistan plan a house before they pay for drawings.' },
  { path: '/contact', title: 'Contact | ArchiCraft AI', description: 'Send a message to the ArchiCraft AI team.' },
  { path: '/support', title: 'Help and Support | ArchiCraft AI', description: 'Help with your account, your brief or your drawings on ArchiCraft AI.' },
  { path: '/privacy', title: 'Privacy Policy | ArchiCraft AI', description: 'How ArchiCraft AI stores and protects your account, designs and messages.' },
  { path: '/terms', title: 'Terms of Use | ArchiCraft AI', description: 'Terms of use for ArchiCraft AI, and what a concept design is and is not.' },
  { path: '/refund', title: 'Refund Policy | ArchiCraft AI', description: 'Refund policy of ArchiCraft AI.' },
  { path: '/acceptable-use', title: 'Acceptable Use | ArchiCraft AI', description: 'What is and is not allowed on ArchiCraft AI.' },
  { path: '/signup', title: 'Create Your Account | ArchiCraft AI', description: 'Create an ArchiCraft AI account and start a house design for your plot.' },
  { path: '/login', title: 'Log In | ArchiCraft AI', description: 'Log in to your ArchiCraft AI house designs.' },
];

/** Pages behind the sign-in, by the start of their address. They are never offered to search engines. */
/** Pages inside an account, by their last word: the same page has the same name for every kind of account. */
const ACCOUNT_PAGES: Record<string, string> = {
  projects: 'My projects', 'planner-2d': '2D floor planner', 'cad-2d': '2D floor planner', 'viewer-3d': '3D house viewer',
  elevation: 'Front elevation', cost: 'Cost estimation', assistant: 'AI design assistant', templates: 'Ready-made designs',
  saved: 'Saved designs', history: 'Design history', shared: 'Shared projects', jobs: 'Jobs and bids', marketplace: 'Marketplace',
  'budget-planner': 'Budget planner', 'construction-tracker': 'Construction tracker', documents: 'Documents',
  notifications: 'Notifications', complaints: 'Report a problem', profile: 'Profile', settings: 'Settings', help: 'Help and support',
  billing: 'Billing and plans', messages: 'Messages', 'find-work': 'Find work', 'my-bids': 'My bids', earnings: 'Earnings',
  proposals: 'Proposals', clients: 'Clients', reviews: 'Design reviews', consultations: 'Consultations', validation: 'Plan validation',
  regulations: 'Building regulations', verification: 'Verification', listings: 'My listings', portfolio: 'Portfolio',
  'marketplace-profile': 'My listings', drawings: 'Drawings', progress: 'Site progress', budget: 'Budget', boq: 'Bill of quantities',
  materials: 'Materials', labour: 'Labour', prices: 'Material prices', quotations: 'Quotations', team: 'Team and equipment',
};

const PRIVATE_PAGES: Array<[string, string]> = [
  ['/app/homeowner/new-design', 'New design'],
  ['/app/homeowner/workspace', 'Design workspace'],
  ['/app/homeowner', 'Homeowner dashboard'],
  ['/app/architect', 'Architect portal'],
  ['/app/contractor', 'Contractor portal'],
  ['/app', 'Dashboard'],
  ['/admin', 'Admin console'],
  ['/forgot-password', 'Forgot password'],
  ['/reset-password', 'Reset password'],
  ['/verify-email', 'Confirm email'],
];

export function pageMeta(pathname: string): PageMeta {
  const path = pathname.length > 1 ? pathname.replace(/\/+$/, '') : pathname;
  const found = PUBLIC_PAGES.find((p) => p.path === (path === '/register' ? '/signup' : path));
  if (found) return found;
  const account = path.match(/^\/app\/(?:homeowner|architect|contractor)\/([a-z0-9-]+)$/);
  if (account && ACCOUNT_PAGES[account[1]]) return { path, title: `${ACCOUNT_PAGES[account[1]]} | ${SITE_NAME}`, description: PUBLIC_PAGES[0].description, index: false };
  const own = PRIVATE_PAGES.find(([p]) => path === p || path.startsWith(`${p}/`));
  return { path, title: `${own ? own[1] : 'House design for Pakistani plots'} | ${SITE_NAME}`, description: PUBLIC_PAGES[0].description, index: false };
}
