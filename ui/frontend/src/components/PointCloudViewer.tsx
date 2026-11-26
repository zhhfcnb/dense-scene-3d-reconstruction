import { useCallback, useEffect, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { PLYLoader } from 'three/examples/jsm/loaders/PLYLoader.js'
import { cameraPreset } from './cameraLink'
import type { CameraLink, CameraPose, ReferenceFrame, Triple } from './cameraLink'

interface PointCloudViewerProps {
  url: string | null
  fallbackUrl?: string | null
  label: string
  originalPoints?: number | null
  runId?: string
  cameraLink?: CameraLink
  reference?: ReferenceFrame
  pointSize?: number
}

export default function PointCloudViewer({
  url, fallbackUrl, label, originalPoints, runId, cameraLink, reference, pointSize = 2,
}: PointCloudViewerProps) {
  const mountRef = useRef<HTMLDivElement>(null)
  const resetRef = useRef<(() => void) | null>(null)
  const keyboardRef = useRef<((key: string) => void) | null>(null)
  const materialRef = useRef<THREE.PointsMaterial | null>(null)
  const guidesRef = useRef<THREE.Group | null>(null)
  const [guidesVisible, setGuidesVisible] = useState(true)
  const guidesVisibleRef = useRef(true)
  const pointSizeRef = useRef(pointSize)
  const [status, setStatus] = useState<'idle' | 'loading' | 'ready' | 'error'>('idle')
  const [message, setMessage] = useState('Select a point cloud to begin.')
  const [displayedPoints, setDisplayedPoints] = useState<number | null>(null)
  const [fullscreenError, setFullscreenError] = useState('')
  const cx = reference?.center[0], cy = reference?.center[1], cz = reference?.center[2]
  const referenceRadius = reference?.radius

  useEffect(() => { guidesVisibleRef.current = guidesVisible; if (guidesRef.current) guidesRef.current.visible = guidesVisible }, [guidesVisible])

  useEffect(() => {
    pointSizeRef.current = pointSize
    if (materialRef.current) materialRef.current.size = pointSize
  }, [pointSize])

  useEffect(() => {
    const mount = mountRef.current
    if (!mount || !url) {
      setStatus('idle')
      setMessage('This point cloud is unavailable for the selected run.')
      return
    }
    setStatus('loading')
    setDisplayedPoints(null)
    setMessage('Loading interactive preview…')
    const abort = new AbortController()
    let disposed = false
    const scene = new THREE.Scene()
    scene.background = new THREE.Color(0x08121e)
    const camera = new THREE.PerspectiveCamera(46, 1, 0.001, 10000)
    let renderer: THREE.WebGLRenderer
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' })
    } catch {
      setStatus('error')
      setMessage('Interactive viewer unavailable. Showing the saved preview when available.')
      return
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    renderer.outputColorSpace = THREE.SRGBColorSpace
    renderer.domElement.setAttribute('aria-hidden', 'true')
    mount.appendChild(renderer.domElement)
    const contextLost = (event: Event) => {
      event.preventDefault()
      setStatus('error')
      setMessage('Graphics context lost. Showing the saved preview when available.')
    }
    renderer.domElement.addEventListener('webglcontextlost', contextLost)
    const controls = new OrbitControls(camera, renderer.domElement)
    controls.enableDamping = false
    controls.screenSpacePanning = true
    let points: THREE.Points<THREE.BufferGeometry, THREE.PointsMaterial> | null = null
    const guides = new THREE.Group()
    guidesRef.current = guides
    scene.add(guides)
    let unsubscribe: (() => void) | undefined
    let applying = false
    let isReady = false
    const id = Symbol('viewer')
    const serialize = (): CameraPose => ({
      position: camera.position.toArray() as Triple,
      target: controls.target.toArray() as Triple,
      up: camera.up.toArray() as Triple,
    })
    const publish = () => {
      const pose = serialize()
      // Readable DOM state supports diagnostics without exposing Three.js internals.
      mount.dataset.cameraPose = JSON.stringify(pose)
      if (isReady && !applying) cameraLink?.publish(pose, id)
    }
    const apply = (pose: CameraPose) => {
      applying = true
      camera.position.fromArray(pose.position)
      camera.up.fromArray(pose.up)
      controls.target.fromArray(pose.target)
      controls.update()
      applying = false
      mount.dataset.cameraPose = JSON.stringify(serialize())
    }
    controls.addEventListener('change', publish)
    const resize = () => {
      const width = Math.max(mount.clientWidth, 1), height = Math.max(mount.clientHeight, 1)
      renderer.setSize(width, height, false)
      camera.aspect = width / height
      camera.updateProjectionMatrix()
    }
    const observer = new ResizeObserver(resize)
    observer.observe(mount)
    resize()
    let frame = 0
    const animate = () => {
      renderer.render(scene, camera)
      frame = requestAnimationFrame(animate)
    }
    animate()

    fetch(url, { signal: abort.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error('Point cloud request failed')
        return response.arrayBuffer()
      })
      .then((buffer) => {
        if (disposed) return
        const geometry = new PLYLoader().parse(buffer)
        geometry.computeBoundingSphere()
        const sphere = geometry.boundingSphere
        if (!sphere || !geometry.getAttribute('position').count) {
          geometry.dispose()
          throw new Error('Empty point cloud')
        }
        const radius = referenceRadius ?? Math.max(sphere.radius, 0.1)
        const grid = new THREE.GridHelper(radius * 3.4, 18, 0x34617a, 0x163044)
        grid.position.y = -radius * 0.65
        grid.material.transparent = true
        grid.material.opacity = 0.38
        const axes = new THREE.AxesHelper(radius * 0.25)
        axes.position.set(-radius, -radius * 0.65, 0)
        guides.add(grid, axes)
        guides.visible = guidesVisibleRef.current
        if (cx !== undefined && cy !== undefined && cz !== undefined) {
          geometry.translate(-cx, -cy, -cz)
        } else {
          geometry.translate(-sphere.center.x, -sphere.center.y, -sphere.center.z)
        }
        const material = new THREE.PointsMaterial({
          size: pointSizeRef.current,
          vertexColors: geometry.hasAttribute('color'),
          color: geometry.hasAttribute('color') ? 0xffffff : 0x62c7ef,
          sizeAttenuation: false,
        })
        materialRef.current = material
        points = new THREE.Points(geometry, material)
        points.rotation.x = -Math.PI / 2
        scene.add(points)
        camera.near = radius / 1000
        camera.far = radius * 1000
        camera.updateProjectionMatrix()
        isReady = true
        const home = () => {
          const pose = cameraPreset(radius)
          apply(pose)
          cameraLink?.publish(pose, id)
        }
        resetRef.current = home
        if (cameraLink?.current) apply(cameraLink.current)
        else home()
        unsubscribe = cameraLink?.subscribe(id, apply)
        keyboardRef.current = (key: string) => {
          const offset = camera.position.clone().sub(controls.target)
          const spherical = new THREE.Spherical().setFromVector3(offset)
          if (key === 'ArrowLeft') spherical.theta -= 0.09
          if (key === 'ArrowRight') spherical.theta += 0.09
          if (key === 'ArrowUp') spherical.phi = Math.max(0.12, spherical.phi - 0.09)
          if (key === 'ArrowDown') spherical.phi = Math.min(Math.PI - 0.12, spherical.phi + 0.09)
          if (key === '+' || key === '=') spherical.radius *= 0.88
          if (key === '-') spherical.radius *= 1.12
          if (key.startsWith('pan-')) {
            const direction = new THREE.Vector3().subVectors(camera.position, controls.target)
            const right = new THREE.Vector3().crossVectors(camera.up, direction).normalize()
            const shift = right.multiplyScalar(radius * (key === 'pan-left' ? -0.06 : 0.06))
            camera.position.add(shift)
            controls.target.add(shift)
          } else {
            camera.position.copy(controls.target).add(offset.setFromSpherical(spherical))
          }
          controls.update()
        }
        setDisplayedPoints(geometry.getAttribute('position').count)
        setStatus('ready')
        setMessage('Interactive preview loaded.')
      })
      .catch(() => {
        if (disposed) return
        setStatus('error')
        setMessage('Interactive viewer unavailable. Showing the saved preview when available.')
      })

    return () => {
      disposed = true
      abort.abort()
      observer.disconnect()
      cancelAnimationFrame(frame)
      unsubscribe?.()
      resetRef.current = null
      keyboardRef.current = null
      controls.removeEventListener('change', publish)
      controls.dispose()
      if (points) { points.geometry.dispose(); points.material.dispose() }
      materialRef.current = null
      guides.traverse((object) => {
        if (object instanceof THREE.LineSegments) {
          object.geometry.dispose()
          const materials = Array.isArray(object.material) ? object.material : [object.material]
          materials.forEach((material) => material.dispose())
        }
      })
      guidesRef.current = null
      renderer.domElement.removeEventListener('webglcontextlost', contextLost)
      renderer.dispose()
      renderer.domElement.remove()
      delete mount.dataset.cameraPose
    }
  }, [url, cameraLink, cx, cy, cz, referenceRadius])

  const toggleFullscreen = useCallback(async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen()
      else await mountRef.current?.requestFullscreen()
    } catch { setFullscreenError('Fullscreen is unavailable in this browser. You can still use the viewer here.') }
  }, [])
  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', '+', '=', '-'].includes(event.key)) return
    event.preventDefault()
    keyboardRef.current?.(event.shiftKey && event.key === 'ArrowLeft' ? 'pan-left'
      : event.shiftKey && event.key === 'ArrowRight' ? 'pan-right' : event.key)
  }

  return (
    <section className="viewer-shell" aria-label={label + ' point cloud viewer'} data-viewer-status={status}>
      <div ref={mountRef} className="viewer-canvas" tabIndex={0} onKeyDown={handleKeyDown} aria-label={label + '. Arrow keys rotate, Shift plus left or right pans, plus or minus zooms.'}>
        <div className="viewer-hud" aria-hidden="true"><span>Spatial view / XYZ</span><span>{status === 'ready' ? 'Interactive' : 'Initializing'}</span></div>
        {status === 'error' && fallbackUrl && <img className="viewer-fallback" src={fallbackUrl} alt={label + ' saved reconstruction preview'} width="1280" height="720" />}
        {status !== 'ready' && <div className={'viewer-loading ' + (status === 'error' ? 'viewer-error' : '')}>{status === 'loading' && <span className="viewer-loader" />}{message}</div>}
      </div>
      <div className="viewer-toolbar">
        <div><strong>{label}</strong><span>{runId || 'No run'} · {originalPoints == null ? 'Original count unavailable' : formatInteger(originalPoints) + ' original points'}</span></div>
        <div className="viewer-actions">
          <button type="button" className="quiet-button" aria-pressed={guidesVisible} onClick={() => setGuidesVisible((value) => !value)}>Spatial guides</button>
          <button type="button" className="quiet-button" onClick={() => resetRef.current?.()} disabled={status !== 'ready'}>Reset camera</button>
          <button type="button" className="quiet-button" onClick={toggleFullscreen}>Fullscreen</button>
        </div>
      </div>
      <p className={'viewer-status ' + status} aria-live="polite">{fullscreenError || (status === 'ready'
        ? (displayedPoints == null ? '' : formatInteger(displayedPoints) + ' displayed points · ') + 'Drag to rotate · right-drag to pan · scroll to zoom. Keyboard controls available.'
        : message)}</p>
    </section>
  )
}
function formatInteger(value: number) { return new Intl.NumberFormat('en-US').format(value) }
