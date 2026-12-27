/**
 * The first frame of the 3D stage as a picture (public/hero/poster_*.webp, about 30 KB), taken from the same camera, so the
 * house is there while the 3D files load and nothing jumps when they arrive.
 */
export const HeroPoster: React.FC<{ hidden?: boolean }> = ({ hidden = false }) => (
  <picture>
    <source media="(min-width: 1024px)" srcSet="/hero/poster_wide.webp" width={1800} height={1013} />
    <img
      src="/hero/poster_tall.webp"
      alt="A 10 marla house in 3D, made by ArchiCraft"
      width={721}
      height={1561}
      fetchPriority="high"
      className={`absolute inset-0 h-full w-full object-cover object-bottom transition-opacity duration-700 lg:object-center ${hidden ? 'opacity-0' : 'opacity-100'}`}
    />
  </picture>
);
