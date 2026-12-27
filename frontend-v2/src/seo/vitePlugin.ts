/**
 * After the normal build, writes one ready HTML file per public page (house-design/5-marla.html ...), app.html for every
 * other address, and sitemap.xml. A visitor gets the same React site; a search engine or a link preview also gets the
 * right title, description, picture and text without running it.
 */
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import type { Plugin, ResolvedConfig } from 'vite';

/** What prerender.tsx hands over for each page. */
export interface BuiltPage {
  meta: { path: string; title: string; description: string; image?: string };
  html: string;
  data: object[];
  images: string[];
}

const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

export function searchPages(): Plugin {
  let config: ResolvedConfig;
  return {
    name: 'archicraft-search-pages',
    apply: 'build',
    configResolved(c) {
      config = c;
    },
    async closeBundle() {
      const { createServer } = await import('vite');
      const react = (await import('@vitejs/plugin-react')).default;
      const server = await createServer({ root: config.root, configFile: false, plugins: [react()], appType: 'custom', logLevel: 'error', server: { middlewareMode: true, hmr: false, ws: false }, optimizeDeps: { noDiscovery: true, include: [] } });
      try {
        const { build } = (await server.ssrLoadModule('/src/seo/prerender.tsx')) as { build: () => BuiltPage[] };
        const { SITE_NAME, SITE_URL } = (await server.ssrLoadModule('/src/seo/pages.ts')) as { SITE_NAME: string; SITE_URL: string };
        const out = join(config.root, config.build.outDir);
        const shell = readFileSync(join(out, 'index.html'), 'utf8');
        const slot = /<!--page-->[\s\S]*?<!--\/page-->/;
        if (!slot.test(shell) || !shell.includes('<div id="root"></div>')) throw new Error('index.html has lost its page markers');
        const pages = build();
        for (const { meta, html, data } of pages) {
          const image = SITE_URL + (meta.image ?? '/og.jpg');
          const url = SITE_URL + meta.path;
          const head = [
            `<title>${esc(meta.title)}</title>`,
            `<meta name="description" content="${esc(meta.description)}" />`,
            '<meta name="robots" content="index,follow,max-image-preview:large" />',
            `<link rel="canonical" href="${url}" />`,
            ...(meta.path === '/' ? ['<link rel="preload" as="image" href="/hero/poster_wide.webp" media="(min-width: 1024px)" fetchpriority="high" />', '<link rel="preload" as="image" href="/hero/poster_tall.webp" media="(max-width: 1023px)" fetchpriority="high" />'] : []),
            '<meta property="og:type" content="website" />',
            `<meta property="og:site_name" content="${SITE_NAME}" />`,
            `<meta property="og:title" content="${esc(meta.title)}" />`,
            `<meta property="og:description" content="${esc(meta.description)}" />`,
            `<meta property="og:url" content="${url}" />`,
            `<meta property="og:image" content="${image}" />`,
            '<meta name="twitter:card" content="summary_large_image" />',
            ...data.map((d) => `<script type="application/ld+json">${JSON.stringify(d).replace(/</g, '\\u003c')}</script>`),
          ].join('\n    ');
          const file = join(out, meta.path === '/' ? 'index.html' : `${meta.path.slice(1)}.html`);
          mkdirSync(dirname(file), { recursive: true });
          writeFileSync(file, shell.replace(slot, () => head).replace('<div id="root"></div>', () => `<div id="root">${html}</div>`));
        }
        writeFileSync(join(out, 'app.html'), shell.replace(slot, `<title>${SITE_NAME}</title>\n    <meta name="robots" content="noindex" />`));
        const urls = pages.map(({ meta, images }) => `  <url><loc>${SITE_URL}${meta.path}</loc>${images.map((i) => `<image:image><image:loc>${SITE_URL}${i}</image:loc></image:image>`).join('')}</url>`);
        writeFileSync(join(out, 'sitemap.xml'), `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n${urls.join('\n')}\n</urlset>\n`);
        config.logger.info(`search pages: ${pages.length} written, with sitemap.xml`);
      } finally {
        await server.close();
      }
    },
  };
}
