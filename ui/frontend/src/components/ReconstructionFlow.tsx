import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { referenceFrame } from './cameraLink'
import type { Dataset, ReconstructionJob, RunDetail, RunSummary } from '../types'

const Viewer = lazy(() => import('./PointCloudViewer'))
const stages = ['Preparing images', 'Feature extraction', 'Feature matching', 'Sparse reconstruction', 'Dense reconstruction', 'Point cloud processing', 'Complete']
type Mode = 'select' | 'uploading' | 'processing' | 'loading' | 'result' | 'failed'
type Source = 'saved' | 'dataset' | 'upload'

interface Props {
  datasets: Dataset[]
  runs: RunSummary[]
  onCompleted: (runId?: string) => Promise<void>
  onStory: () => void
}

export default function ReconstructionFlow({ datasets, runs, onCompleted, onStory }: Props) {
  const [restored] = useState(readSessionJob)
  const [mode, setMode] = useState<Mode>(restored ? 'processing' : 'select')
  const [source, setSource] = useState<Source>('saved')
  const [savedId, setSavedId] = useState('')
  const [dataset, setDataset] = useState('gerrard_hall')
  const [preset, setPreset] = useState('smoke')
  const [files, setFiles] = useState<File[]>([])
  const [filePreviews, setFilePreviews] = useState<Array<{ name: string; url: string }>>([])
  const [job, setJob] = useState<ReconstructionJob | null>(restored)
  const [jobId, setJobId] = useState(restored?.job_id || '')
  const [result, setResult] = useState<RunDetail | null>(null)
  const [error, setError] = useState('')
  const [networkError, setNetworkError] = useState('')
  const [uploaded, setUploaded] = useState(0)
  const [clock, setClock] = useState(Date.now())
  const [startedAt, setStartedAt] = useState(restored?.started_at ? Date.parse(restored.started_at) : 0)
  const [pointSize, setPointSize] = useState(2)
  const [confirmed, setConfirmed] = useState(false)
  const [savedResult, setSavedResult] = useState(false)
  const mounted = useRef(true)
  const successfulRuns = runs.filter((run) => run.status === 'PASS' && run.backend !== 'Not available')
  const selectedSaved = savedId || successfulRuns[0]?.run_id || ''
  const required = preset === 'smoke' ? 30 : 60
  const available = datasets.find((item) => item.id === dataset)
  const active = ['uploading', 'processing', 'loading'].includes(mode)

  useEffect(() => {
    const previews = files.filter((file) => /\.(jpe?g|png)$/i.test(file.name)).slice(0, 6).map((file) => ({ name: file.name, url: URL.createObjectURL(file) }))
    setFilePreviews(previews)
    return () => previews.forEach((item) => URL.revokeObjectURL(item.url))
  }, [files])

  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])

  useEffect(() => {
    if (!active) return
    const timer = window.setInterval(() => setClock(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [active])

  useEffect(() => {
    if (!jobId) return
    let disposed = false, pending = false
    const poll = async () => {
      if (pending || disposed) return
      pending = true
      try {
        const next = await api.job(jobId)
        if (disposed) return
        setNetworkError('')
        setJob(next)
        if (next.status === 'FAIL') {
          sessionStorage.removeItem('dense-scene-job')
          setError(next.error || 'Reconstruction stopped. Review the execution log and check image overlap and sharpness.')
          setMode('failed')
          window.clearInterval(timer)
        } else if (next.status === 'PASS' && next.run_id) {
          const detail = await api.run(next.run_id)
          if (disposed) return
          window.clearInterval(timer)
          sessionStorage.removeItem('dense-scene-job')
          setResult(detail)
          setMode('result')
          await onCompleted(next.run_id)
        }
      } catch (reason) {
        if (!disposed && message(reason).includes('job was not found')) {
          window.clearInterval(timer)
          sessionStorage.removeItem('dense-scene-job')
          setError('The server no longer has this live job. Check the saved runs for its result before starting again.')
          setMode('failed')
        } else if (!disposed) setNetworkError(message(reason) + ' Reconnecting to this job; do not start a second reconstruction.')
      } finally { pending = false }
    }
    const timer = window.setInterval(() => { void poll() }, 1200)
    void poll()
    return () => { disposed = true; window.clearInterval(timer) }
  }, [jobId, onCompleted])

  const selectFiles = (selection: FileList | null) => {
    const next = Array.from(selection || []).sort((a, b) => a.name.localeCompare(b.name, 'en', { numeric: true }))
    setFiles(next)
    setError('')
    if (next.some((file) => !/\.(jpe?g|png)$/i.test(file.name))) setError('Use JPG, JPEG or PNG photographs. Export HEIC photos as JPEG first.')
    else if (next.length > 120 || next.some((file) => file.size > 20 * 1024 * 1024) || next.reduce((sum, file) => sum + file.size, 0) > 500 * 1024 * 1024) setError('Upload limit: 120 images, 20 MB per image, 500 MB per scene.')
  }

  const start = async () => {
    setError(''); setNetworkError(''); setStartedAt(Date.now()); setClock(Date.now()); setUploaded(0)
    setResult(null); setSavedResult(source === 'saved'); setJob(null); setJobId('')
    try {
      if (source === 'saved') {
        setMode('loading')
        const detail = await api.run(selectedSaved)
        if (!mounted.current) return
        if (!detail.artifacts.point_clouds.processed_dense.exists) throw new Error('The processed dense PLY is missing. Choose another completed run.')
        setResult(detail)
        await onCompleted(detail.summary.run_id)
        if (mounted.current) setMode('result')
        return
      }
      let uploadId: string | undefined
      if (source === 'upload') {
        setMode('uploading')
        const session = await api.createUpload()
        uploadId = session.upload_id
        for (let index = 0; index < files.length; index++) {
          if (!mounted.current) return
          await api.uploadImage(uploadId, files[index])
          if (mounted.current) setUploaded(index + 1)
        }
      }
      setMode('processing')
      const next = await api.startReconstruction(dataset, preset, uploadId)
      if (!mounted.current) return
      sessionStorage.setItem('dense-scene-job', JSON.stringify(next))
      setJob(next); setJobId(next.job_id)
    } catch (reason) {
      if (mounted.current) { setError(message(reason)); setMode('failed') }
    }
  }

  const reset = () => { setMode('select'); setJobId(''); setJob(null); setResult(null); setConfirmed(false); setError('') }
  const stageIndex = Math.max(0, stages.indexOf(job?.stage || 'Preparing images'))
  const canStart = source === 'saved' ? Boolean(selectedSaved) : confirmed && (source === 'upload' ? files.length >= required && !error : (available?.image_count || 0) >= required)
  const elapsed = Math.max(0, Math.floor((clock - startedAt) / 1000))

  return (
    <div className="flow-page">
      <div className="flow-title"><div><span className="instrument-label">Reconstruction workspace</span><h1>Images in. Spatial evidence out.</h1><p>Select a source, follow the process, then explore your reconstruction.</p></div><span className="flow-engine">COLMAP <span aria-hidden="true">/</span> OpenMVS <span aria-hidden="true">/</span> Open3D</span></div>
      <ol className="flow-route" aria-label="Workflow"><li className={mode === 'select' ? 'current' : 'done'}><span>01</span> Select images</li><li className={active ? 'current' : mode === 'result' ? 'done' : ''}><span>02</span> {savedResult ? 'Load result' : 'Process scene'}</li><li className={mode === 'result' ? 'current' : ''}><span>03</span> Explore in 3D</li></ol>

      {mode === 'select' && <div className="flow-selection">
        <div className="flow-source-options" aria-label="Image source">{([
          ['saved', 'Load a saved result', 'Ready for a live presentation. Uses an existing successful reconstruction.'],
          ['dataset', 'Reconstruct a local dataset', 'Run the complete pipeline on Gerrard Hall or a collected scene.'],
          ['upload', 'Select your photographs', 'Upload overlapping images of one static scene from this computer.'],
        ] as const).map(([id, title, copy]) => <button key={id} type="button" aria-pressed={source === id} className={'source-option ' + (source === id ? 'selected' : '')} onClick={() => { setSource(id); setError(''); setConfirmed(false) }}><span className="source-indicator" aria-hidden="true">{source === id ? '●' : '○'}</span><strong>{title}</strong><span>{copy}</span></button>)}</div>
        <section className="flow-source-panel">
          <div className="evidence-heading"><span>{source === 'saved' ? 'Precomputed reconstruction' : 'New reconstruction input'}</span><span>{source === 'saved' ? 'No recomputation' : 'Real pipeline execution'}</span></div>
          <div className="flow-fields">
            {source === 'saved' ? <><label htmlFor="flow-saved">Successful run</label><select id="flow-saved" value={selectedSaved} onChange={(event) => setSavedId(event.target.value)}>{successfulRuns.map((run) => <option key={run.run_id} value={run.run_id}>{run.run_id} / {run.dataset} / {run.input_images} images</option>)}</select><p className="flow-hint">Loads recorded metrics and the processed dense point cloud. This is a saved result, not a new training or reconstruction run.</p></> : <>
              {source === 'upload' ? <><label htmlFor="flow-files">Scene photographs</label><input id="flow-files" type="file" accept=".jpg,.jpeg,.png" multiple onChange={(event) => selectFiles(event.target.files)} /><div className="selected-file-summary"><strong>{files.length} images selected</strong><span>{(files.reduce((sum, file) => sum + file.size, 0) / 1024 / 1024).toFixed(1)} MB · JPG / PNG</span></div>{filePreviews.length > 0 && <div className="flow-upload-thumbnails">{filePreviews.map((item) => <img key={item.url} src={item.url} alt={item.name} width="140" height="100" />)}</div>}{files.length > 0 && <div className="file-name-samples">{files.slice(0, 5).map((file) => <span key={file.name}>{file.name}</span>)}{files.length > 5 && <span>+ {files.length - 5} more</span>}</div>}<p className="flow-hint">Use one lens, a stationary scene and 60–80% overlap. Upload 30–120 sharp photos in capture order. Originals remain on your computer; a separate local copy is stored for this run.</p></> : <><label htmlFor="flow-dataset">Dataset</label><select id="flow-dataset" value={dataset} onChange={(event) => setDataset(event.target.value)}>{datasets.map((item) => <option key={item.id} value={item.id}>{item.name} / {item.image_count} images</option>)}</select>{!available?.available && <p className="flow-hint">No images are available. Add photographs to {available?.expected_directory} or choose another source.</p>}</>}
              <label htmlFor="flow-preset">Reconstruction size</label><select id="flow-preset" value={preset} onChange={(event) => setPreset(event.target.value)}><option value="smoke">Smoke / 30 images / up to 1800 px</option><option value="standard">Standard / 60 images / up to 1800 px</option></select><p className="flow-hint">This preset uses a contiguous subset of {required} images. Reconstruction quality depends on overlap, focus and scene texture.</p>
              <label className="flow-consent"><input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} /><span>Start a real reconstruction. It may take several minutes. Existing results will not be overwritten.</span></label>
            </>}
            {error && <p role="alert" className="inline-error">{error}</p>}
            <button className="primary-button flow-start" type="button" disabled={!canStart} onClick={() => { void start() }}>{source === 'saved' ? 'Load saved reconstruction' : 'Start reconstruction'} <span aria-hidden="true">→</span></button>
          </div>
        </section>
      </div>}

      {active && <section className="flow-processing" aria-label="Processing progress">
        <div className="process-visual"><div className="process-orbit" aria-hidden="true"><span /><span /><span /><i /></div><span className="instrument-label">{mode === 'uploading' ? 'Transferring scene images' : mode === 'loading' ? 'Loading saved evidence' : 'Reconstruction active'}</span><h2>{mode === 'uploading' ? 'Building your input set.' : mode === 'loading' ? 'Preparing the 3D view.' : job?.stage || 'Preparing images'}</h2><p>{mode === 'uploading' ? `${uploaded} / ${files.length} images uploaded and validated` : mode === 'loading' ? 'Reading an existing run. No reconstruction is being rerun.' : 'Progress follows real pipeline events. Dense reconstruction can remain on one stage for several minutes.'}</p><div className="process-readout"><span>Elapsed <strong>{Math.floor(elapsed / 60)}:{String(elapsed % 60).padStart(2, '0')}</strong></span>{mode === 'processing' && <span>Completed <strong>{job?.completed_stages || 0} / {stages.length} stages</strong></span>}</div><div className="process-activity" aria-hidden="true"><span /></div></div>
        <div className="process-evidence">{mode === 'processing' && <ol className="live-stage-list">{stages.map((stage, index) => <li key={stage} className={index < stageIndex ? 'complete' : index === stageIndex ? 'current' : ''}><span>{index < stageIndex ? '✓' : String(index + 1).padStart(2, '0')}</span><div><strong>{stage}</strong><small>{index < stageIndex ? 'Completed' : index === stageIndex ? 'Running' : 'Pending'}</small></div></li>)}</ol>}{networkError && <p className="inline-error" role="status">{networkError}</p>}<details className="flow-log" open={Boolean(networkError)}><summary>Execution log</summary><pre>{job?.logs?.join('\n') || 'Waiting for the next pipeline event…'}</pre></details></div>
      </section>}

      {mode === 'failed' && <section className="flow-failure" role="alert"><span className="instrument-label">Process stopped</span><h2>The reconstruction needs attention.</h2><p>{error}</p><details className="flow-log" open><summary>Execution log</summary><pre>{job?.logs?.join('\n') || 'The process did not start. Check the selected images and input requirements.'}</pre></details><button type="button" className="quiet-button" onClick={reset}>Return to image selection</button></section>}

      {mode === 'result' && result && <section className="flow-result"><div className="result-heading"><div><span className="instrument-label">{savedResult ? 'Saved reconstruction loaded' : 'Reconstruction completed'}</span><h2>Your scene, in three dimensions.</h2><p>{result.summary.run_id} · Processed dense point cloud</p></div><div className="result-actions"><button type="button" className="quiet-button" onClick={reset}>Choose another input</button><button type="button" className="primary-button" onClick={onStory}>Explore the story</button></div></div><div className="result-measurements"><span>Registered <strong>{result.metrics.registered_images} / {result.metrics.input_images}</strong></span><span>Sparse <strong>{format(result.metrics.sparse_points)}</strong></span><span>Raw dense <strong>{format(result.metrics.dense_points)}</strong></span><span>Processed <strong>{format(result.metrics.processed_dense_points)}</strong></span><label>Display point size <input aria-label="Result point size" type="range" min="1" max="4" step="0.5" value={pointSize} onChange={(event) => setPointSize(Number(event.target.value))} /><output>{pointSize.toFixed(1)} px</output></label></div><Suspense fallback={<div className="viewer-suspense">Loading interactive 3D viewer…</div>}><Viewer url={result.artifacts.point_clouds.processed_dense.preview_url} fallbackUrl={result.artifacts.dense_preview?.url} label="Final processed reconstruction" originalPoints={result.metrics.processed_dense_points} runId={result.summary.run_id} reference={referenceFrame(result.metrics.bounds_min, result.metrics.bounds_max)} pointSize={pointSize} /></Suspense><p className="result-help">Drag to rotate · right-drag to pan · scroll to zoom · use Reset camera to return. This is a measured point-cloud reconstruction; it is not a guaranteed watertight or textured mesh.</p></section>}
    </div>
  )
}

function message(error: unknown) { return error instanceof Error ? error.message : String(error) }
function format(value?: number) { return value === undefined ? 'Not recorded' : new Intl.NumberFormat('en').format(value) }
function readSessionJob(): ReconstructionJob | null {
  try {
    const value = JSON.parse(sessionStorage.getItem('dense-scene-job') || 'null') as ReconstructionJob | null
    return value && /^[a-f0-9]{32}$/.test(value.job_id) ? value : null
  } catch { return null }
}
