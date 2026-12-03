import { Suspense, useEffect, useMemo, useRef, useState } from 'react'
import { Canvas, useThree } from '@react-three/fiber'
import { OrbitControls, useGLTF } from '@react-three/drei'
import { BoxGeometry, EdgesGeometry } from 'three'
import { getModelCatalog } from '../api'
import { CadBoundary } from '../three/CadModel'
import { realify } from '../three/cadMaterials'
import { MM } from '../three/explode'
import type { CatalogEntry } from '../types'
import { ModelBadge } from './tabs/PartsTab'

function WireBox({ size, color }: { size: number[]; color: string }) {
  const geom = useMemo(() => new EdgesGeometry(new BoxGeometry(size[0] * MM, size[1] * MM, size[2] * MM)), [size])
  useEffect(() => () => geom.dispose(), [geom])
  return (
    <lineSegments geometry={geom}>
      <lineBasicMaterial color={color} />
    </lineSegments>
  )
}

function InvalidateOnMount() {
  const invalidate = useThree((s) => s.invalidate)
  useEffect(() => {
    invalidate()
  }, [invalidate])
  return null
}

function Glb({ url }: { url: string }) {
  const { scene } = useGLTF(url)
  const obj = useMemo(() => realify(scene), [scene])
  const invalidate = useThree((s) => s.invalidate)
  useEffect(() => {
    invalidate()
  }, [obj, invalidate])
  return (
    <group scale={MM}>
      <primitive object={obj} />
    </group>
  )
}

function Tile({ e }: { e: CatalogEntry }) {
  const ref = useRef<HTMLDivElement>(null)
  const [visible, setVisible] = useState(false)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const io = new IntersectionObserver(([en]) => en.isIntersecting && setVisible(true), { rootMargin: '200px' })
    io.observe(el)
    return () => io.disconnect()
  }, [])
  const size = e.size_mm?.length === 3 ? e.size_mm : [20, 10, 20]
  const bbox = e.bbox_mm?.length === 3 ? e.bbox_mm : null
  const r = Math.max(...(bbox ?? size)) * MM
  return (
    <div className="gallery-tile" ref={ref}>
      <div className="gallery-view">
        {!e.glb_url ? (
          'not converted yet'
        ) : visible ? (
          <Canvas
            key={e.key}
            frameloop="demand"
            camera={{ position: [r * 1.6, r * 1.2, r * 1.6], fov: 35, near: r / 100, far: r * 50 }}
            dpr={1}
          >
            <color attach="background" args={['#0b1a22']} />
            <ambientLight intensity={0.8} />
            <directionalLight position={[3, 5, 2]} intensity={2} />
            <InvalidateOnMount />
            <CadBoundary>
              <Suspense fallback={null}>
                <Glb url={e.glb_url} />
              </Suspense>
            </CadBoundary>
            {bbox && <WireBox size={bbox} color="#3fd8ff" />}
            <WireBox size={size} color="#ffb347" />
            <axesHelper args={[Math.max(...size) * MM * 0.6]} />
            <OrbitControls makeDefault enableZoom={false} target={[0, 0, 0]} />
          </Canvas>
        ) : null}
      </div>
      <div className="gallery-cap">
        <div>
          <span className="k">{e.key}</span> <ModelBadge asset={{ tier: e.tier, key: e.key, glb_url: e.glb_url, source_url: null, license: e.license, attribution: e.attribution, bbox_mm: e.bbox_mm, note: '' }} />
        </div>
        <div>{e.title}</div>
        <div>bbox {bbox ? bbox.map((v) => v.toFixed(1)).join(' x ') : '-'} mm</div>
        <div>nominal {size.join(' x ')} mm</div>
      </div>
    </div>
  )
}

/** Dev page (?gallery): every catalog model with its bbox (cyan), nominal size (amber) and RGB axes. */
export default function ModelGallery() {
  const [items, setItems] = useState<CatalogEntry[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    getModelCatalog()
      .then((c) => setItems(Array.isArray(c) ? c : []))
      .catch((e: Error) => setError(e.message))
  }, [])
  return (
    <div className="gallery">
      <h1>MODEL GALLERY</h1>
      <div className="gallery-legend">cyan = actual bbox · amber = nominal size · axes: X red, Y green, Z blue</div>
      {error && <div>Could not load the catalog ({error}). Is the backend up and does it serve /api/partlib/catalog?</div>}
      {!error && items === null && <div>loading...</div>}
      {items && items.length === 0 && <div>The catalog is empty.</div>}
      <div className="gallery-grid">{items?.map((e) => <Tile key={e.key} e={e} />)}</div>
    </div>
  )
}
