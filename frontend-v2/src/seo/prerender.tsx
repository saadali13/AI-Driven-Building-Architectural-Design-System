/** Run by the build (vite.config.ts): the text and links of each public page as plain HTML, for search engines and link previews. */
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { HOUSES, PUBLIC_PAGES, SITE_NAME, SITE_URL, SIZE_PAGES, type PageMeta } from './pages';
import { BylawsPage, ConstructionCostPage, FrontElevationPage, HouseDesignIndexPage, HouseSizePage, NakshaPage } from './SearchPages';
import type { BuiltPage } from './vitePlugin';
import { BrandMark } from '../components/BrandMark';

const FULL: Record<string, React.ReactNode> = {
  '/house-design': <HouseDesignIndexPage />,
  '/front-elevation-design': <FrontElevationPage />,
  '/house-construction-cost': <ConstructionCostPage />,
  '/building-bylaws': <BylawsPage />,
  '/ghar-ka-naksha': <NakshaPage />,
  ...Object.fromEntries(SIZE_PAGES.map((p) => [p.path, <HouseSizePage key={p.slug} slug={p.slug} />])),
};

const Short: React.FC<{ page: PageMeta }> = ({ page }) => (
  <div className="max-w-[1200px] mx-auto px-4 sm:px-6 pt-20 pb-16 space-y-6">
    <h1 className="max-w-3xl text-4xl sm:text-6xl leading-[1.05] font-extrabold tracking-[-0.03em]">{page.path === '/' ? 'Your house, drawn to the bylaws.' : page.title.split(' | ')[0]}</h1>
    <p className="max-w-2xl text-lg leading-relaxed text-slate-500">{page.description}</p>
  </div>
);

const Shell: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div className="min-h-screen bg-canvas text-ink-900">
    <div className="px-6 pt-6"><a href="/" className="inline-flex items-center gap-2.5 text-[17px] font-semibold tracking-tight"><BrandMark size={30} />ArchiCraft</a></div>
    <main className="min-h-screen">{children}</main>
    <nav aria-label="Pages" className="max-w-[1200px] mx-auto px-4 sm:px-6 py-10 flex flex-wrap gap-x-6 gap-y-3 text-sm">
      {PUBLIC_PAGES.filter((p) => p.path !== '/login').map((p) => <a key={p.path} href={p.path}>{p.title.split(' | ')[0]}</a>)}
    </nav>
  </div>
);

function data(page: PageMeta): object[] {
  const org = { '@type': 'Organization', '@id': `${SITE_URL}/#org`, name: SITE_NAME, url: `${SITE_URL}/`, logo: `${SITE_URL}/icon-512.png` };
  if (page.path === '/') {
    return [{ '@context': 'https://schema.org', '@graph': [org, { '@type': 'WebSite', '@id': `${SITE_URL}/#site`, name: SITE_NAME, alternateName: ['ArchiCraft', 'archicraft.site'], url: `${SITE_URL}/`, publisher: { '@id': `${SITE_URL}/#org` } }] }];
  }
  const up = page.path.startsWith('/house-design/') ? [['House designs', '/house-design']] : [];
  return [{
    '@context': 'https://schema.org',
    '@type': 'BreadcrumbList',
    itemListElement: [['Home', '/'], ...up, [page.title.split(/ \| |: /)[0], page.path]].map(([name, path], i) => ({ '@type': 'ListItem', position: i + 1, name, item: SITE_URL + path })),
  }];
}

export function build(): BuiltPage[] {
  return PUBLIC_PAGES.map((meta) => {
    const keys = SIZE_PAGES.find((p) => p.path === meta.path)?.keys ?? (['/gallery', '/front-elevation-design'].includes(meta.path) ? HOUSES.map((h) => h.key) : []);
    return {
      meta,
      html: renderToStaticMarkup(<MemoryRouter initialEntries={[meta.path]}><Shell>{FULL[meta.path] ?? <Short page={meta} />}</Shell></MemoryRouter>),
      data: data(meta),
      images: keys.flatMap((k) => ['3d_front_right', 'elevation', 'plan'].map((n) => `/gallery/${k}/${n}.webp`)),
    };
  });
}
