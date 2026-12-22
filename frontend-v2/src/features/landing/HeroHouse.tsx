import { useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { buildHouse, type Scene3D } from '../../components/architectural/House3DViewer';

/**
 * Hero 3D: the real 10 Marla gallery house, built from its scene JSON (generation/scene3d.py output) with the
 * same builder the workspace 3D viewer uses. It turns slowly; it stops when off-screen or with reduced motion.
 * Loaded lazily by the landing page after the hero text has painted.
 */


function addHeroTree(root: THREE.Group, x: number, z: number, scale = 1.0) {
  const g = new THREE.Group();
  const trunkMat = new THREE.MeshStandardMaterial({ color: '#5D4037', roughness: 0.92 });
  const leafLight = new THREE.MeshStandardMaterial({ color: '#61933F', roughness: 0.82, flatShading: true });
  const leafDark = new THREE.MeshStandardMaterial({ color: '#4B782E', roughness: 0.85, flatShading: true });

  const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.32 * scale, 0.45 * scale, 5.2 * scale, 7), trunkMat);
  trunk.position.y = 2.6 * scale;
  trunk.castShadow = true;
  trunk.receiveShadow = true;
  g.add(trunk);

  const blobs: Array<[number, number, number, number, THREE.Material]> = [
    [0, 6.2 * scale, 0, 2.5 * scale, leafLight],
    [-1.1 * scale, 5.6 * scale, 0.6 * scale, 1.85 * scale, leafDark],
    [1.0 * scale, 5.8 * scale, -0.5 * scale, 1.75 * scale, leafLight],
    [0.2 * scale, 7.1 * scale, 0.3 * scale, 1.65 * scale, leafDark],
  ];
  for (const [bx, by, bz, r, mat] of blobs) {
    const m = new THREE.Mesh(new THREE.IcosahedronGeometry(r, 1), mat);
    m.position.set(bx, by, bz);
    m.castShadow = true;
    m.receiveShadow = true;
    g.add(m);
  }
  g.position.set(x, 0, z);
  root.add(g);
}

function prepare(scene: Scene3D) {
  // Seen from outside only: skip furniture, stairs and door leaves (most of the meshes, none visible).
  const built = buildHouse({ ...scene, furniture: [], stairs: [], leaves: [] });
  const { root } = built;
  // Remove the oversized green horizon ground and neighbour boxes so we build a clean circular sandy vignette diorama.
  [built.surroundGroup, built.ground, built.plainGround].forEach((o) => o && root.remove(o));

  const w = scene.plot.w;
  const l = scene.plot.l;
  const cx = w / 2;
  const cz = -l / 2;
  const discRadius = Math.max(w, l) * 1.85;

  // Circular muted sand/stone ground disc (extends past vignette so rim never shows a flat/diagonal edge)
  const sandMat = new THREE.MeshStandardMaterial({ color: '#BEB498', roughness: 0.96 });
  const sandDisc = new THREE.Mesh(new THREE.CylinderGeometry(discRadius, discRadius, 0.2, 64), sandMat);
  sandDisc.position.set(cx, -0.14, cz + 6);
  sandDisc.receiveShadow = true;
  root.add(sandDisc);

  // Grass verge along front boundary
  const vergeMat = new THREE.MeshStandardMaterial({ color: '#8AAF54', roughness: 0.9 });
  const verge = new THREE.Mesh(new THREE.BoxGeometry(discRadius * 1.9, 0.12, 4.5), vergeMat);
  verge.position.set(cx, -0.04, 2.2);
  verge.receiveShadow = true;
  root.add(verge);

  // Road running along the front, extending across the disc so it fades cleanly inside the radial mask
  const roadLen = discRadius * 1.95;
  const roadMat = new THREE.MeshStandardMaterial({ color: '#53585F', roughness: 0.9 });
  const kerbMat = new THREE.MeshStandardMaterial({ color: '#C6C2B6', roughness: 0.8 });
  const dashMat = new THREE.MeshStandardMaterial({ color: '#F3F4F6', roughness: 0.65 });

  const road = new THREE.Mesh(new THREE.BoxGeometry(roadLen, 0.12, 13.5), roadMat);
  road.position.set(cx, -0.05, 11.4);
  road.receiveShadow = true;
  root.add(road);

  const kerb = new THREE.Mesh(new THREE.BoxGeometry(roadLen, 0.22, 0.5), kerbMat);
  kerb.position.set(cx, 0.04, 4.5);
  kerb.receiveShadow = true;
  root.add(kerb);

  for (let dx = cx - roadLen / 2 + 8; dx < cx + roadLen / 2 - 8; dx += 13) {
    const dash = new THREE.Mesh(new THREE.BoxGeometry(5.5, 0.03, 0.45), dashMat);
    dash.position.set(dx, 0.02, 11.4);
    root.add(dash);
  }

  // At least 5 trees framing the plot & street verge (matching the poster's lush silhouettes)
  addHeroTree(root, -7.5, 2.5, 1.05);
  addHeroTree(root, -13.0, 2.0, 0.85);
  addHeroTree(root, w + 7.5, 2.5, 1.1);
  addHeroTree(root, w + 12.5, 1.5, 0.85);
  addHeroTree(root, -6.5, -l * 0.45, 0.95);
  addHeroTree(root, w + 7.0, -l * 0.55, 1.0);

  root.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (mesh.isMesh) {
      mesh.castShadow = true;
      mesh.receiveShadow = true;
    }
  });
  return root;
}

const HALF_RPM_RAD_PER_SEC = (Math.PI * 2) / 120; // 0.5 rotations per minute

function House({
  scene,
  spin,
  dragYawRef,
}: {
  scene: Scene3D;
  spin: boolean;
  dragYawRef: React.MutableRefObject<number>;
}) {
  const turn = useRef<THREE.Group>(null);
  const model = useMemo(() => prepare(scene), [scene]);
  const { w, l } = scene.plot;
  useFrame(({ clock }, dt) => {
    if (!turn.current) return;
    if (dragYawRef.current !== 0) {
      turn.current.rotation.y += dragYawRef.current;
      dragYawRef.current = 0;
    }
    if (!spin) return;
    turn.current.rotation.y += Math.min(dt, 0.05) * HALF_RPM_RAD_PER_SEC;
    turn.current.position.y = Math.sin(clock.elapsedTime * 0.6) * 0.6;      // gentle float
  });
  return (
    <group ref={turn} rotation={[0, -0.1, 0]}>
      <primitive object={model} position={[-w / 2, 0, l / 2]} />
    </group>
  );
}

function Rig({ radius }: { radius: number }) {
  const { camera, size } = useThree();
  useEffect(() => {
    const narrow = size.width < size.height * 1.1;
    const r = narrow ? radius * 1.36 : radius * 1.06;
    camera.position.set(r * 0.62, r * 0.46, r * 0.78);
    camera.lookAt(0, 6, 0);
    camera.updateProjectionMatrix();
  }, [camera, radius, size.width, size.height]);
  return null;
}

export default function HeroHouse({
  sceneUrl,
  reduced,
  onReady,
  onError,
}: {
  sceneUrl: string;
  reduced: boolean;
  onReady?: () => void;
  onError?: () => void;
}) {
  const wrapRef = useRef<HTMLDivElement>(null);
  const [scene, setScene] = useState<Scene3D | null>(null);
  const [visible, setVisible] = useState(true);
  const [tabHidden, setTabHidden] = useState(() =>
    typeof document !== 'undefined' ? document.hidden : false
  );
  const [pausedByUser, setPausedByUser] = useState(false);
  const idleTimerRef = useRef<number | null>(null);
  const dragActiveRef = useRef(false);
  const lastXRef = useRef(0);
  const dragYawRef = useRef(0);

  const pauseAndScheduleResume = () => {
    setPausedByUser(true);
    if (idleTimerRef.current !== null) window.clearTimeout(idleTimerRef.current);
    idleTimerRef.current = window.setTimeout(() => {
      setPausedByUser(false);
    }, 3000);
  };

  useEffect(() => {
    const onVis = () => setTabHidden(document.hidden);
    document.addEventListener('visibilitychange', onVis);
    return () => {
      document.removeEventListener('visibilitychange', onVis);
      if (idleTimerRef.current !== null) window.clearTimeout(idleTimerRef.current);
    };
  }, []);

  useEffect(() => {
    let alive = true;
    fetch(sceneUrl)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then((data: Scene3D) => {
        if (alive) setScene(data);
      })
      .catch(() => {
        if (alive) onError?.();
      });
    return () => {
      alive = false;
    };
  }, [sceneUrl]);

  useEffect(() => {
    const el = wrapRef.current;
    if (!el || typeof IntersectionObserver === 'undefined') return;
    const obs = new IntersectionObserver(([e]) => setVisible(e.isIntersecting), { threshold: 0.02 });
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  const radius = scene ? Math.max(scene.plot.w, scene.plot.l) * 2.05 : 120;

  const shouldSpin = visible && !tabHidden && !reduced && !pausedByUser;

  return (
    <div
      ref={wrapRef}
      className="absolute inset-0"
      aria-hidden="true"
      onPointerDown={(e) => {
        dragActiveRef.current = true;
        lastXRef.current = e.clientX;
        pauseAndScheduleResume();
      }}
      onPointerMove={(e) => {
        if (!dragActiveRef.current) return;
        const dx = e.clientX - lastXRef.current;
        lastXRef.current = e.clientX;
        dragYawRef.current += dx * 0.008;
        pauseAndScheduleResume();
      }}
      onPointerUp={() => {
        dragActiveRef.current = false;
      }}
      onPointerCancel={() => {
        dragActiveRef.current = false;
      }}
      onTouchStart={() => pauseAndScheduleResume()}
    >
      {scene && (
        <Canvas
          shadows
          dpr={[1, 1.5]}
          frameloop={visible && !tabHidden && !reduced ? 'always' : 'demand'}
          camera={{ fov: 30, near: 1, far: 2000, position: [70, 40, 70] }}
          gl={{ antialias: true, powerPreference: 'high-performance', alpha: true }}
          onCreated={({ gl }) => {
            gl.toneMapping = THREE.ACESFilmicToneMapping;
            gl.toneMappingExposure = 1.05;
            gl.domElement.addEventListener('webglcontextlost', () => onError?.(), { once: true });
            onReady?.();
          }}
        >
          <hemisphereLight args={['#EEF2F6', '#3B372B', 0.92]} />
          <directionalLight
            position={[-48, 82, 58]}
            intensity={2.4}
            color="#FFF4DF"
            castShadow
            shadow-mapSize={[1024, 1024]}
            shadow-camera-left={-85}
            shadow-camera-right={85}
            shadow-camera-top={85}
            shadow-camera-bottom={-85}
            shadow-bias={-0.0004}
          />
          <directionalLight position={[55, 35, -50]} intensity={0.45} color="#B8C4CE" />
          <Rig radius={radius} />
          <House scene={scene} spin={shouldSpin} dragYawRef={dragYawRef} />
        </Canvas>
      )}
    </div>
  );
}
