import { useEffect, useRef, useState } from 'react';

export interface GalleryItem {
  id: string;
  plot: string;
  size: string;
  style: string;
  plan: string;
  plan_first?: string;
  elevation: string;
  view3d: string;
  view3d_alt?: string;
  photo3d?: string;
  photo_elevation?: string;
  source_project?: string;
  summary?: string;
  cost_pkr?: string;
}

const FALLBACK_ITEMS: GalleryItem[] = [
  {
    id: '5_marla',
    plot: '5 Marla',
    size: "25' x 45'",
    style: 'Modern Minimal White',
    plan: '/gallery/5m/plan.webp',
    elevation: '/gallery/5m/elevation.webp',
    view3d: '/gallery/5m/3d_front_right.webp',
    view3d_alt: '/gallery/5m/3d_front_left.webp',
  },
  {
    id: '7_marla',
    plot: '7 Marla',
    size: "30' x 55'",
    style: 'Spanish Revival Villa',
    plan: '/gallery/7m/plan.webp',
    elevation: '/gallery/7m/elevation.webp',
    view3d: '/gallery/7m/3d_front_right.webp',
    view3d_alt: '/gallery/7m/3d_front_left.webp',
  },
  {
    id: '10_marla',
    plot: '10 Marla',
    size: "35' x 65'",
    style: 'Modern Box-Frame',
    plan: '/gallery/10m/plan.webp',
    elevation: '/gallery/10m/elevation.webp',
    view3d: '/gallery/10m/3d_front_right.webp',
    view3d_alt: '/gallery/10m/3d_front_left.webp',
  },
  {
    id: '1_kanal',
    plot: '1 Kanal',
    size: "50' x 90'",
    style: 'Classical Pakistani Classic',
    plan: '/gallery/1k/plan.webp',
    elevation: '/gallery/1k/elevation.webp',
    view3d: '/gallery/1k/3d_front_right.webp',
    view3d_alt: '/gallery/1k/3d_front_left.webp',
  },
];

export function useGalleryManifest() {
  const [items, setItems] = useState<GalleryItem[]>(FALLBACK_ITEMS);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    fetch('/gallery/manifest.json')
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!alive || !data || !Array.isArray(data.items) || data.items.length === 0) return;
        setItems(data.items);
      })
      .catch(() => {
        // Keep fallback manifest structure
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  return { items, loading };
}

export function useInView<T extends HTMLElement>(threshold = 0.12) {
  const ref = useRef<T | null>(null);
  const [inView, setInView] = useState(() => {
    if (typeof window === 'undefined') return true;
    if (typeof window.IntersectionObserver === 'undefined') return true;
    return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
  });

  useEffect(() => {
    const el = ref.current;
    if (!el || inView || typeof IntersectionObserver === 'undefined') return;
    const obs = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setInView(true);
          obs.disconnect();
        }
      },
      { threshold }
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, [inView, threshold]);

  return { ref, inView };
}
