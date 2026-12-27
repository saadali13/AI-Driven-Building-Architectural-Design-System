import { useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { pageMeta, SITE_URL } from '../seo/pages';

function setTag(selector: string, make: () => HTMLElement, attr: string, value: string | null) {
  let el = document.head.querySelector(selector);
  if (value === null) {
    el?.remove();
    return;
  }
  if (!el) {
    el = make();
    document.head.appendChild(el);
  }
  el.setAttribute(attr, value);
}

const metaTag = (key: 'name' | 'property', id: string) => () => {
  const el = document.createElement('meta');
  el.setAttribute(key, id);
  return el;
};

/** Keeps the page's title, description and address tags right while the visitor moves between pages. */
export const RouteMeta: React.FC = () => {
  const { pathname } = useLocation();

  useEffect(() => {
    const meta = pageMeta(pathname);
    const indexed = meta.index !== false;
    document.title = meta.title;
    setTag('meta[name="description"]', metaTag('name', 'description'), 'content', meta.description);
    setTag('meta[name="robots"]', metaTag('name', 'robots'), 'content', indexed ? 'index,follow,max-image-preview:large' : 'noindex');
    setTag('link[rel="canonical"]', () => {
      const el = document.createElement('link');
      el.setAttribute('rel', 'canonical');
      return el;
    }, 'href', indexed ? SITE_URL + meta.path : null);
  }, [pathname]);

  return null;
};
