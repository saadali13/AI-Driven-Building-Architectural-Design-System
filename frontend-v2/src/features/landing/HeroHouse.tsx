import { useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { buildHouse, mergeStaticGroup, type Scene3D } from '../../components/architectural/House3DViewer';

/**
 * The 3D stage behind the landing page: the real 10 Marla gallery house, built from its scene JSON with the same
 * builder as the workspace viewer. Scrolling moves the camera through four shots (corner, opened floors, plot from
 * above, street). The ground dissolves into the page colour through fog, so there is no edge anywhere.
 */

const PAGE = '#0C1115';

export interface StageShot {
  /** azimuth from the street and elevation in degrees, distance as a multiple of the plot, height looked at, floors apart (ft) */
  az: number;
  el: number;
  dist: number;
  y: number;
  lift: number;
}

export const SHOTS: StageShot[] = [
  { az: 36, el: 11, dist: 1.86, y: 12, lift: 0 },
  { az: 58, el: 27, dist: 2.42, y: 20, lift: 13 },
  { az: 20, el: 62, dist: 2.35, y: 0, lift: 0 },
  { az: -24, el: 5, dist: 1.72, y: 12, lift: 0 },
];

const ease = (t: number) => t * t * (3 - 2 * t);

function shotAt(p: number): StageShot {
  const n = SHOTS.length - 1;
  const x = Math.min(n, Math.max(0, p * n));
  const i = Math.min(n - 1, Math.floor(x));
  // each shot rests for a while before the camera leaves it
  const t = ease(Math.min(1, Math.max(0, (x - i - 0.22) / 0.56)));
  const a = SHOTS[i], b = SHOTS[i + 1];
  const mix = (k: keyof StageShot) => a[k] + (b[k] - a[k]) * t;
  return { az: mix('az'), el: mix('el'), dist: mix('dist'), y: mix('y'), lift: mix('lift') };
}

function softDisc(inner: string): THREE.CanvasTexture {
  const c = document.createElement('canvas');
  c.width = c.height = 512;
  const g = c.getContext('2d');
  if (g) {
    const r = g.createRadialGradient(256, 256, 0, 256, 256, 256);
    r.addColorStop(0, inner);
    r.addColorStop(0.35, inner);
    r.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = r;
    g.fillRect(0, 0, 512, 512);
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function prepare(scene: Scene3D, light: boolean) {
  const built = buildHouse(light ? { ...scene, furniture: scene.furniture.filter((f) => (f.type || '').includes('car')) } : scene);
  const { root, byLevel, ceilings } = built;
  [built.surroundGroup, built.ground, built.plainGround].forEach((o) => o && root.remove(o));
  Object.values(byLevel).forEach((g) => mergeStaticGroup(g));
  Object.values(ceilings).forEach((g) => mergeStaticGroup(g));

  const { w, l } = scene.plot;
  const site = new THREE.Group();
  // ground that is simply gone before it could show an edge
  const ground = new THREE.Mesh(
    new THREE.PlaneGeometry(420, 420),
    new THREE.MeshStandardMaterial({ map: softDisc('#25343D'), transparent: true, roughness: 1, metalness: 0, depthWrite: false })
  );
  ground.rotation.x = -Math.PI / 2;
  ground.position.set(w / 2, -0.12, -l / 2);
  ground.receiveShadow = true;
  site.add(ground);
  const grid = new THREE.GridHelper(420, 84, '#47606E', '#47606E');
  (grid.material as THREE.Material).transparent = true;
  (grid.material as THREE.Material).opacity = 0.16;
  grid.position.set(w / 2, -0.08, -l / 2);
  site.add(grid);

  // the plot line, and the building line the by-laws leave: drawn on the ground
  const line = (pts: [number, number][], color: string, dashed: boolean) => {
    const g = new THREE.BufferGeometry().setFromPoints([...pts, pts[0]].map(([x, y]) => new THREE.Vector3(x, 0.32, -y)));
    const m = dashed
      ? new THREE.LineDashedMaterial({ color, dashSize: 1.6, gapSize: 1.0, transparent: true })
      : new THREE.LineBasicMaterial({ color, transparent: true });
    const o = new THREE.Line(g, m);
    if (dashed) o.computeLineDistances();
    return o;
  };
  const encl = scene.rooms.filter((r) => r.level === 0 && (r.enclosed !== false || r.category === 'porch'));
  const x0 = Math.min(...encl.map((r) => r.x0)), x1 = Math.max(...encl.map((r) => r.x1));
  const y0 = Math.min(...encl.map((r) => r.y0)), y1 = Math.max(...encl.map((r) => r.y1));
  const marks = new THREE.Group();
  marks.add(line([[-1.4, -1.4], [w + 1.4, -1.4], [w + 1.4, l + 1.4], [-1.4, l + 1.4]], '#C2E76B', false));
  marks.add(line([[x0 - 0.3, y0 - 0.3], [x1 + 0.3, y0 - 0.3], [x1 + 0.3, y1 + 0.3], [x0 - 0.3, y1 + 0.3]], '#74D3C4', true));
  site.add(marks);
  root.add(site);
  return { root, byLevel, ceilings, marks };
}

function Stage({ scene, progress, reduced, light, drag, onFirstFrame }: {
  scene: Scene3D;
  progress: React.MutableRefObject<number>;
  reduced: boolean;
  light: boolean;
  drag: React.MutableRefObject<number>;
  onFirstFrame: () => void;
}) {
  const { camera, size } = useThree();
  const model = useMemo(() => prepare(scene, light), [scene, light]);
  const smooth = useRef(0);
  const yaw = useRef(0);
  const idle = useRef(0);
  const first = useRef(true);
  const { w, l } = scene.plot;

  useFrame((_, dt) => {
    const k = reduced ? 1 : 1 - Math.exp(-Math.min(dt, 0.1) * 5);
    smooth.current += (progress.current - smooth.current) * k;
    const p = reduced ? 0 : smooth.current;
    const s = shotAt(p);
    yaw.current += drag.current;
    drag.current = 0;
    yaw.current *= p > 0.08 ? 0.94 : 1;
    // a slow sway while the visitor reads the first screen
    if (!reduced) idle.current += Math.min(dt, 0.05);
    const sway = reduced ? 0 : Math.sin(idle.current * 0.16) * 9 * Math.max(0, 1 - p * 8);
    const cam = camera as THREE.PerspectiveCamera;
    const wide = size.width >= 1024;
    const base = Math.max(w * 1.15, l) * (wide ? 1 : Math.min(1.55, Math.max(1.02, 0.98 / Math.max(0.42, size.width / size.height) ** 0.55)));
    const a = ((s.az + sway + yaw.current) * Math.PI) / 180, e = (s.el * Math.PI) / 180;
    const d = base * s.dist;
    const cx = w / 2, cz = -l * 0.42;
    cam.position.set(cx + Math.sin(a) * Math.cos(e) * d, s.y + Math.sin(e) * d, cz + Math.cos(a) * Math.cos(e) * d);
    if (cam.position.y < 4) cam.position.y = 4;
    cam.lookAt(cx, s.y, cz);
    // the house stands to the right of the words on a wide screen, under them on a phone
    if (wide) cam.setViewOffset(size.width, size.height, -size.width * 0.225, 0, size.width, size.height);
    else cam.setViewOffset(size.width, size.height, 0, -size.height * 0.2, size.width, size.height);
    for (const [lv, g] of Object.entries(model.byLevel)) g.position.y = Number(lv) * s.lift;
    for (const [lv, g] of Object.entries(model.ceilings)) g.position.y = (Number(lv) + 0.92) * s.lift;
    const onPlan = Math.max(0, 1 - Math.abs(p * (SHOTS.length - 1) - 2) * 1.7);
    model.marks.children.forEach((c) => {
      const m = (c as THREE.Line).material as THREE.Material;
      m.opacity = 0.18 + 0.82 * onPlan;
    });
    if (first.current) {
      first.current = false;
      onFirstFrame();
    }
  });
  return <primitive object={model.root} />;
}

export default function HeroHouse({ sceneUrl, reduced, progress, onReady, onError }: {
  sceneUrl: string;
  reduced: boolean;
  /** 0..1 along the pinned stage, written by the page on scroll */
  progress: React.MutableRefObject<number>;
  onReady?: () => void;
  onError?: () => void;
}) {
  const wrap = useRef<HTMLDivElement>(null);
  const [scene, setScene] = useState<Scene3D | null>(null);
  const [visible, setVisible] = useState(true);
  const [hidden, setHidden] = useState(() => (typeof document !== 'undefined' ? document.hidden : false));
  const drag = useRef(0);
  const last = useRef<number | null>(null);
  const light = typeof window !== 'undefined' && (window.innerWidth < 768 || (navigator.hardwareConcurrency || 8) <= 4);

  useEffect(() => {
    const f = () => setHidden(document.hidden);
    document.addEventListener('visibilitychange', f);
    return () => document.removeEventListener('visibilitychange', f);
  }, []);

  useEffect(() => {
    let alive = true;
    fetch(sceneUrl)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then((d: Scene3D) => { if (alive) setScene(d); })
      .catch(() => { if (alive) onError?.(); });
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sceneUrl]);

  useEffect(() => {
    const el = wrap.current;
    if (!el || typeof IntersectionObserver === 'undefined') return;
    const o = new IntersectionObserver(([e]) => setVisible(e.isIntersecting), { threshold: 0.01 });
    o.observe(el);
    return () => o.disconnect();
  }, []);

  return (
    <div
      ref={wrap}
      className="absolute inset-0 touch-pan-y"
      aria-hidden="true"
      onPointerDown={(e) => { last.current = e.clientX; }}
      onPointerMove={(e) => {
        if (last.current === null) return;
        drag.current -= (e.clientX - last.current) * 0.28;
        last.current = e.clientX;
      }}
      onPointerUp={() => { last.current = null; }}
      onPointerLeave={() => { last.current = null; }}
      onPointerCancel={() => { last.current = null; }}
    >
      {scene && (
        <Canvas
          shadows
          dpr={light ? [1, 1.4] : [1, 1.75]}
          frameloop={visible && !hidden ? (reduced ? 'demand' : 'always') : 'never'}
          camera={{ fov: 34, near: 1, far: 900 }}
          gl={{ antialias: true, alpha: true, powerPreference: 'high-performance' }}
          onCreated={({ gl, scene: s }) => {
            gl.toneMapping = THREE.ACESFilmicToneMapping;
            gl.toneMappingExposure = 1.02;
            s.fog = new THREE.Fog(PAGE, 150, 330);
            gl.domElement.addEventListener('webglcontextlost', () => onError?.(), { once: true });
          }}
        >
          <hemisphereLight args={['#C8DAE8', '#2B3238', 0.85]} />
          <directionalLight
            position={[-46, 74, 62]}
            intensity={2.7}
            color="#FFE9C9"
            castShadow
            shadow-mapSize={light ? [1024, 1024] : [2048, 2048]}
            shadow-camera-left={-70}
            shadow-camera-right={90}
            shadow-camera-top={80}
            shadow-camera-bottom={-80}
            shadow-camera-far={260}
            shadow-bias={-0.0004}
            shadow-normalBias={0.05}
          />
          <directionalLight position={[70, 30, -60]} intensity={0.7} color="#86AFC8" />
          <Stage scene={scene} progress={progress} reduced={reduced} light={light} drag={drag} onFirstFrame={() => onReady?.()} />
        </Canvas>
      )}
    </div>
  );
}
