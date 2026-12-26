import React, { useEffect, useId, useLayoutEffect, useRef, useState } from 'react';
import './PillNav.css';

export interface PillNavItem {
  label: string;
  href?: string;
  icon?: React.ReactNode;
  ariaLabel?: string;
}

export interface PillNavProps {
  items: PillNavItem[];
  logo?: React.ReactNode | string;
  logoAlt?: string;
  logoHref?: string;
  activeHref?: string;
  defaultActiveIndex?: number;
  onItemClick?: (item: PillNavItem, index: number, event: React.MouseEvent | React.KeyboardEvent) => void;
  linkComponent?: React.ElementType;
  theme?: 'dark' | 'light';
  layout?: 'split' | 'joined';
  size?: 'sm' | 'md' | 'lg';
  surface?: 'glass' | 'solid' | 'none';
  itemStyle?: 'pill' | 'plain';
  hoverEffect?: 'fill' | 'glide' | 'none';
  indicator?: 'dot' | 'pill' | 'none';
  highlightColor?: string;
  highlightTextColor?: string;
  barColor?: string;
  textColor?: string;
  bounce?: number;
  stretch?: number;
  intro?: boolean;
  collapse?: 'auto' | 'always' | 'never';
  onMenuToggle?: (open: boolean) => void;
  ariaLabel?: string;
  className?: string;
  style?: React.CSSProperties;
}

const THEMES: Record<'dark' | 'light', Record<string, string>> = {
  dark: {
    '--pn-surface': 'var(--surface-1, #14171b)',
    '--pn-solid': 'var(--surface-1, #14171b)',
    '--pn-edge': 'var(--border, rgba(255, 255, 255, 0.08))',
    '--pn-rim': 'rgba(255, 255, 255, 0.06)',
    '--pn-shadow': '0 10px 28px -18px rgba(0, 0, 0, 0.75)',
    '--pn-text': 'var(--muted, rgba(244, 244, 245, 0.65))',
    '--pn-strong': 'var(--ink, #f4f4f5)',
    '--pn-pill': 'var(--accent, #C2E76B)',
    '--pn-pill-ink': 'var(--on-accent, #11150C)',
    '--pn-pill-shadow': '0 4px 12px -4px rgba(0, 0, 0, 0.45)',
    '--pn-dot': 'var(--accent, #C2E76B)',
    '--pn-ring': 'rgba(194, 231, 107, 0.65)',
    '--pn-row-hover': 'rgba(255, 255, 255, 0.06)',
  },
  light: {
    '--pn-surface': 'var(--surface-1, #ffffff)',
    '--pn-solid': 'var(--surface-1, #ffffff)',
    '--pn-edge': 'var(--border, rgba(24, 24, 27, 0.1))',
    '--pn-rim': 'rgba(255, 255, 255, 0.9)',
    '--pn-shadow': '0 10px 28px -18px rgba(24, 24, 27, 0.2)',
    '--pn-text': 'var(--muted, rgba(24, 24, 27, 0.62))',
    '--pn-strong': 'var(--ink, #18181b)',
    '--pn-pill': 'var(--accent, #C2E76B)',
    '--pn-pill-ink': 'var(--on-accent, #11150C)',
    '--pn-pill-shadow': '0 4px 12px -6px rgba(24, 24, 27, 0.22)',
    '--pn-dot': '#18181b',
    '--pn-ring': 'rgba(24, 24, 27, 0.45)',
    '--pn-row-hover': 'rgba(24, 24, 27, 0.05)',
  },
};

const SIZES = {
  sm: { '--pn-h': '36px', '--pn-pad': '3px', '--pn-inner': '30px', '--pn-x': '12px', '--pn-font': '12px', '--pn-gap': '6px' },
  md: { '--pn-h': '42px', '--pn-pad': '4px', '--pn-inner': '34px', '--pn-x': '14px', '--pn-font': '13px', '--pn-gap': '8px' },
  lg: { '--pn-h': '48px', '--pn-pad': '5px', '--pn-inner': '38px', '--pn-x': '18px', '--pn-font': '14px', '--pn-gap': '10px' },
};

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));

const contrastInk = (color?: string) => {
  const hex = String(color || '').trim().replace('#', '');
  if (!/^([0-9a-f]{3}|[0-9a-f]{6})$/i.test(hex)) return null;
  const full = hex.length === 3 ? hex.split('').map((c) => c + c).join('') : hex;
  const ch = (i: number) => {
    const v = parseInt(full.slice(i, i + 2), 16) / 255;
    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * ch(0) + 0.7152 * ch(2) + 0.0722 * ch(4) > 0.36 ? '#11150C' : '#ffffff';
};

const PillNav: React.FC<PillNavProps> = ({
  items = [],
  logo,
  logoAlt = 'Logo',
  logoHref = '#',
  activeHref,
  defaultActiveIndex = 0,
  onItemClick,
  linkComponent: LinkComponent = 'a',
  theme = 'dark',
  layout = 'joined',
  size = 'md',
  surface = 'solid',
  itemStyle = 'plain',
  hoverEffect = 'glide',
  indicator = 'pill',
  highlightColor,
  highlightTextColor,
  barColor,
  textColor,
  bounce = 0.25,
  stretch = 0.45,
  collapse = 'auto',
  onMenuToggle,
  ariaLabel = 'Workspace views',
  className = '',
  style,
}) => {
  const panelId = useId();
  const rootRef = useRef<HTMLElement | null>(null);
  const trackRef = useRef<HTMLDivElement | null>(null);
  const glideRef = useRef<HTMLSpanElement | null>(null);
  const inkRef = useRef<HTMLDivElement | null>(null);
  const dotRef = useRef<HTMLSpanElement | null>(null);
  const toggleRef = useRef<HTMLButtonElement | null>(null);
  const measureRef = useRef<HTMLDivElement | null>(null);
  const measureListRef = useRef<HTMLDivElement | null>(null);
  const slotRefs = useRef<Array<HTMLLIElement | null>>([]);
  const itemRefs = useRef<Array<HTMLElement | null>>([]);
  const engineRef = useRef<{
    enter: (i: number, e?: React.PointerEvent) => void;
    leave: () => void;
    focus: (i: number, e?: React.FocusEvent) => void;
    blur: () => void;
    press: (e?: React.PointerEvent) => void;
    release: () => void;
    refresh: () => void;
  } | null>(null);

  const [selected, setSelected] = useState(defaultActiveIndex);
  const [collapsed, setCollapsed] = useState(collapse === 'always');
  const [open, setOpen] = useState(false);

  const controlled = activeHref !== undefined;
  const activeIndex = controlled ? items.findIndex((item) => item.href === activeHref) : selected;
  const joined = layout === 'joined';
  const fill = hoverEffect === 'fill';
  const glide = !fill && (hoverEffect === 'glide' || indicator === 'pill');

  const settingsRef = useRef({
    hoverEffect,
    indicator,
    activeIndex,
    bounce: clamp(bounce, 0, 1),
    stretch: clamp(stretch, 0, 1),
  });
  settingsRef.current = {
    hoverEffect,
    indicator,
    activeIndex,
    bounce: clamp(bounce, 0, 1),
    stretch: clamp(stretch, 0, 1),
  };

  const palette = THEMES[theme] ?? THEMES.dark;
  const vars: Record<string, string> = { ...palette, ...(SIZES[size] ?? SIZES.md) };
  if (surface === 'glass') vars['--pn-blur'] = 'blur(18px) saturate(1.5)';
  if (surface === 'solid') vars['--pn-blur'] = 'none';
  if (surface === 'none') {
    vars['--pn-surface'] = 'transparent';
    vars['--pn-shadow'] = 'none';
    vars['--pn-blur'] = 'none';
  }
  if (barColor) vars['--pn-surface'] = barColor;
  if (textColor) vars['--pn-strong'] = textColor;
  if (highlightColor) {
    vars['--pn-pill'] = highlightColor;
    vars['--pn-dot'] = highlightColor;
    vars['--pn-pill-ink'] = highlightTextColor || contrastInk(highlightColor) || palette['--pn-pill-ink'];
  }

  useEffect(() => {
    const root = rootRef.current;
    if (!root) return undefined;
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
    const st = { x0: 0, x1: 0, v0: 0, v1: 0, alpha: 0, hover: -1, focus: false, pressing: false, press: 1 };
    const rects: Array<{ left: number; width: number }> = [];
    let trackWidth = 0;
    let trackHeight = 0;
    let raf = 0;
    let last = 0;

    const measure = () => {
      const track = trackRef.current;
      if (!track) return;
      trackWidth = track.offsetWidth;
      trackHeight = track.offsetHeight;
      slotRefs.current.forEach((slot, index) => {
        if (!slot) return;
        rects[index] = { left: slot.offsetLeft, width: slot.offsetWidth };
      });
    };

    const glideIndex = () => {
      const s = settingsRef.current;
      if (s.hoverEffect === 'fill') return -1;
      if (s.hoverEffect === 'glide' && st.hover >= 0) return st.hover;
      return s.indicator === 'pill' ? s.activeIndex : -1;
    };

    const render = () => {
      const glideEl = glideRef.current;
      const ink = inkRef.current;
      const width = Math.max(0, st.x1 - st.x0);
      if (glideEl) {
        glideEl.style.width = `${width}px`;
        glideEl.style.transform = `translate3d(${st.x0}px, 0, 0) scale(${st.press})`;
        glideEl.style.opacity = `${st.alpha}`;
      }
      if (ink) {
        const half = (width * st.press) / 2;
        const center = (st.x0 + st.x1) / 2;
        const inset = (trackHeight * (1 - st.press)) / 2;
        ink.style.clipPath = `inset(${inset}px ${Math.max(0, trackWidth - center - half)}px ${inset}px ${Math.max(0, center - half)}px round ${trackHeight / 2}px)`;
        ink.style.opacity = `${st.alpha}`;
      }
    };

    const tick = (now: number) => {
      raf = 0;
      const s = settingsRef.current;
      const dt = last ? Math.min(0.05, (now - last) / 1000) : 1 / 60;
      last = now;
      const target = rects[glideIndex()];
      const zeta = 1 - 0.55 * s.bounce;
      const base = 520;
      let busy = false;
      if (target) {
        const t0 = target.left;
        const t1 = target.left + target.width;
        if (st.alpha < 0.02 || reduce) {
          st.x0 = t0;
          st.x1 = t1;
          st.v0 = 0;
          st.v1 = 0;
        } else {
          const dir = Math.sign((t0 + t1) / 2 - (st.x0 + st.x1) / 2);
          const lead = base * (1 + 0.9 * s.stretch);
          const trail = base * (1 - 0.5 * s.stretch);
          const k0 = dir < 0 ? lead : dir > 0 ? trail : base;
          const k1 = dir > 0 ? lead : dir < 0 ? trail : base;
          const steps = Math.ceil(dt / (1 / 240));
          const h = dt / steps;
          for (let i = 0; i < steps; i++) {
            st.v0 += (-k0 * (st.x0 - t0) - 2 * zeta * Math.sqrt(k0) * st.v0) * h;
            st.x0 += st.v0 * h;
            st.v1 += (-k1 * (st.x1 - t1) - 2 * zeta * Math.sqrt(k1) * st.v1) * h;
            st.x1 += st.v1 * h;
          }
          busy = Math.abs(st.x0 - t0) > 0.05 || Math.abs(st.x1 - t1) > 0.05 || Math.abs(st.v0) > 0.5 || Math.abs(st.v1) > 0.5;
        }
        st.alpha += (1 - st.alpha) * (reduce ? 1 : 1 - Math.exp(-dt / 0.06));
        if (!reduce && st.alpha < 0.999) busy = true;
      } else {
        st.alpha = 0;
      }
      st.press = st.pressing ? 0.96 : 1;
      render();
      if (busy) raf = requestAnimationFrame(tick);
    };

    const wake = () => {
      if (!raf) {
        last = 0;
        raf = requestAnimationFrame(tick);
      }
    };

    const engine = {
      enter: (i: number, e?: React.PointerEvent) => {
        if (e?.pointerType === 'touch') return;
        st.hover = i;
        st.focus = false;
        wake();
      },
      leave: () => {
        if (st.focus) return;
        st.hover = -1;
        wake();
      },
      focus: (i: number, e?: React.FocusEvent) => {
        const target = e?.target;
        const visible = target instanceof Element && target.matches(':focus-visible');
        st.focus = visible;
        st.hover = visible ? i : st.hover;
        wake();
      },
      blur: () => {
        if (!st.focus) return;
        st.focus = false;
        st.hover = -1;
        wake();
      },
      press: (e?: React.PointerEvent) => {
        if (e && e.button > 0) return;
        st.pressing = true;
        wake();
      },
      release: () => {
        if (!st.pressing) return;
        st.pressing = false;
        wake();
      },
      refresh: () => {
        measure();
        wake();
      },
    };
    engineRef.current = engine;
    measure();
    render();
    wake();

    const ro = new ResizeObserver(() => engine.refresh());
    if (trackRef.current) ro.observe(trackRef.current);
    window.addEventListener('pointerup', engine.release);
    window.addEventListener('pointercancel', engine.release);
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      window.removeEventListener('pointerup', engine.release);
      window.removeEventListener('pointercancel', engine.release);
      engineRef.current = null;
    };
  }, [collapsed, items.length]);

  useEffect(() => {
    engineRef.current?.refresh();
  });

  useLayoutEffect(() => {
    const root = rootRef.current;
    const measureEl = measureRef.current;
    if (!root || !measureEl) return undefined;
    const evaluate = () => {
      if (collapse === 'always' || collapse === 'never') {
        setCollapsed(collapse === 'always');
        return;
      }
      const parent = root.parentElement;
      if (!parent) return;
      const available = parent.clientWidth;
      const listWidth = measureListRef.current?.offsetWidth ?? 0;
      const next = listWidth + 4 > available;
      setCollapsed(next);
    };
    evaluate();
    const ro = new ResizeObserver(evaluate);
    if (root.parentElement) ro.observe(root.parentElement);
    ro.observe(measureEl);
    return () => ro.disconnect();
  }, [collapse, items.length]);

  useEffect(() => {
    if (!collapsed && open) setOpen(false);
  }, [collapsed, open]);

  const choose = (item: PillNavItem, index: number, event: React.MouseEvent | React.KeyboardEvent) => {
    onItemClick?.(item, index, event);
    if (!controlled) setSelected(index);
  };

  const handleKeyDown = (index: number, event: React.KeyboardEvent) => {
    if (items.length === 0) return;
    let nextIdx: number | null = null;
    if (event.key === 'ArrowRight') nextIdx = (index + 1) % items.length;
    else if (event.key === 'ArrowLeft') nextIdx = (index - 1 + items.length) % items.length;
    else if (event.key === 'Home') nextIdx = 0;
    else if (event.key === 'End') nextIdx = items.length - 1;
    if (nextIdx === null) return;
    event.preventDefault();
    itemRefs.current[nextIdx]?.focus();
    choose(items[nextIdx], nextIdx, event);
  };

  const renderAnchor = (item: PillNavItem, props: Record<string, any>, children: React.ReactNode) => {
    if (!item.href) {
      return (
        <button type="button" {...props}>
          {children}
        </button>
      );
    }
    return (
      <LinkComponent href={item.href} {...props}>
        {children}
      </LinkComponent>
    );
  };

  const activeLabel = items[activeIndex]?.label || items[0]?.label || 'Views';

  return (
    <nav
      ref={rootRef}
      className={['pill-nav', joined ? 'pill-nav__surface' : '', className].filter(Boolean).join(' ')}
      data-layout={layout}
      data-items={itemStyle}
      data-collapsed={collapsed ? '' : undefined}
      data-open={open ? '' : undefined}
      style={{ ...vars, ...style } as React.CSSProperties}
      aria-label={ariaLabel}
    >
      {logo && (
        <span className="pill-nav__logo">
          <LinkComponent href={logoHref} className="pill-nav__logo-link" aria-label={logoAlt}>
            {typeof logo === 'string' ? <img src={logo} alt="" /> : logo}
          </LinkComponent>
        </span>
      )}

      {!collapsed && (
        <div className="pill-nav__bar">
          <div ref={trackRef} className="pill-nav__track" onPointerLeave={() => engineRef.current?.leave()}>
            <ul className="pill-nav__list">
              {items.map((item, index) => (
                <li
                  key={item.href || item.label}
                  ref={(el) => {
                    slotRefs.current[index] = el;
                  }}
                  className="pill-nav__slot"
                  onPointerEnter={(e) => engineRef.current?.enter(index, e)}
                  onPointerDown={(e) => engineRef.current?.press(e)}
                  onFocus={(e) => engineRef.current?.focus(index, e)}
                  onBlur={() => engineRef.current?.blur()}
                >
                  {renderAnchor(
                    item,
                    {
                      ref: (el: HTMLElement | null) => {
                        itemRefs.current[index] = el;
                      },
                      className: 'pill-nav__item',
                      'aria-current': index === activeIndex ? 'page' : undefined,
                      'aria-label': item.ariaLabel,
                      onClick: (e: React.MouseEvent) => choose(item, index, e),
                      onKeyDown: (e: React.KeyboardEvent) => handleKeyDown(index, e),
                    },
                    <span className="pill-nav__face">
                      {item.icon}
                      {item.label}
                    </span>
                  )}
                </li>
              ))}
            </ul>
            {glide && <span ref={glideRef} className="pill-nav__glide" aria-hidden="true" />}
            {glide && (
              <div ref={inkRef} className="pill-nav__ink" aria-hidden="true">
                {items.map((item, index) => (
                  <span key={`${item.label}-${index}`} className="pill-nav__ink-item">
                    {item.icon}
                    {item.label}
                  </span>
                ))}
              </div>
            )}
            {indicator === 'dot' && <span ref={dotRef} className="pill-nav__dot" aria-hidden="true" />}
          </div>
        </div>
      )}

      {collapsed && (
        <button
          ref={toggleRef}
          type="button"
          className="pill-nav__toggle pill-nav__toggle--bare"
          aria-expanded={open}
          aria-controls={panelId}
          aria-label={open ? 'Close views menu' : 'Open views menu'}
          onClick={() => {
            const next = !open;
            setOpen(next);
            onMenuToggle?.(next);
          }}
        >
          <span className="pill-nav__collapsed-label">{activeLabel}</span>
          <span className="pill-nav__burger" aria-hidden="true">
            <span className="pill-nav__line pill-nav__line--top" />
            <span className="pill-nav__line pill-nav__line--bottom" />
          </span>
        </button>
      )}

      {collapsed && open && (
        <div id={panelId} className="pill-nav__panel pill-nav__surface">
          <ul className="pill-nav__menu">
            {items.map((item, index) => (
              <li key={item.href || item.label}>
                {renderAnchor(
                  item,
                  {
                    className: 'pill-nav__row',
                    'aria-current': index === activeIndex ? 'page' : undefined,
                    onClick: (e: React.MouseEvent) => {
                      choose(item, index, e);
                      setOpen(false);
                      onMenuToggle?.(false);
                    },
                  },
                  <>
                    {item.icon}
                    {item.label}
                  </>
                )}
              </li>
            ))}
          </ul>
          <span className="pill-nav__rim" />
        </div>
      )}

      <div ref={measureRef} className="pill-nav__measure" aria-hidden="true">
        <div ref={measureListRef} className="pill-nav__list">
          {items.map((item, index) => (
            <span key={`m-${index}`} className="pill-nav__ink-item">
              {item.icon}
              {item.label}
            </span>
          ))}
        </div>
      </div>

      {joined && <span className="pill-nav__rim" />}
    </nav>
  );
};

export default PillNav;
