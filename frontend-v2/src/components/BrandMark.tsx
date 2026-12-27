/** The ArchiCraft mark: a letter A shaped like a gable, with the door swing an architect draws on a plan. Same shape as public/favicon.svg. */
export const BrandMark: React.FC<{ size?: number; className?: string }> = ({ size = 30, className = '' }) => (
  <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" className={`shrink-0 ${className}`}>
    <rect width="64" height="64" rx="14" fill="#0E1417" stroke="rgba(255,255,255,.14)" strokeWidth="1.5" />
    <path d="M32 9 8 53h10.4L32 27.4 45.6 53H56Z" fill="#F4F1EA" />
    <path d="M25.5 53V40.5A12.5 12.5 0 0 1 38 53Z" fill="#C2E76B" />
  </svg>
);
