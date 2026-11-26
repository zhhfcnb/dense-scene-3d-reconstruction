export type Triple = [number, number, number]
export interface CameraPose { position: Triple; target: Triple; up: Triple }
export interface ReferenceFrame { center: Triple; radius: number }

export function referenceFrame(min?: number[], max?: number[]): ReferenceFrame | undefined {
  if (min?.length !== 3 || max?.length !== 3 || ![...min, ...max].every(Number.isFinite)) return undefined
  if (min.some((value, index) => value > max[index])) return undefined
  return {
    center: min.map((value, index) => (value + max[index]) / 2) as Triple,
    radius: Math.max(Math.hypot(...max.map((value, index) => value - min[index])) / 2, 0.1),
  }
}

export function cameraPreset(radius: number, view: 'overview' | 'front' | 'top' = 'overview'): CameraPose {
  const position: Triple = view === 'front' ? [0, 0, radius * 2.5]
    : view === 'top' ? [0, radius * 2.5, 0.001 * radius]
      : [radius * 1.35, radius * 0.85, radius * 1.75]
  return { position, target: [0, 0, 0], up: [0, 1, 0] }
}

// Imperative camera updates avoid a React render for every drag frame.
export function createCameraLink() {
  const listeners = new Map<symbol, (pose: CameraPose) => void>()
  let current: CameraPose | undefined
  return {
    publish(pose: CameraPose, source?: symbol) {
      current = structuredClone(pose)
      listeners.forEach((listener, id) => { if (id !== source) listener(structuredClone(pose)) })
    },
    subscribe(id: symbol, listener: (pose: CameraPose) => void) {
      listeners.set(id, listener)
      if (current) listener(structuredClone(current))
      return () => { listeners.delete(id) }
    },
    get current() { return current ? structuredClone(current) : undefined },
  }
}
export type CameraLink = ReturnType<typeof createCameraLink>
