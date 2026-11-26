import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import type { ComponentProps, ReactNode } from 'react'
import { api } from './api'
import { LineChart } from './components/LineChart'
import StoryStage from './components/StoryStage'
import ReconstructionFlow from './components/ReconstructionFlow'
import type {
  Calibration,
  Dataset,
  Experiments,
  Health,
  Page,
  RunDetail,
  RunSummary,
} from './types'

const NAV_ITEMS: Array<{ id: Page; label: string; note: string }> = [
  { id: 'dashboard', label: 'Story stage', note: 'Explore the reconstruction' },
  { id: 'reconstruction', label: 'Reconstruction', note: 'Launch pipeline' },
  { id: 'viewer', label: '3D Viewer', note: 'Inspect geometry' },
  { id: 'experiments', label: 'Experiments', note: 'Measured results' },
  { id: 'calibration', label: 'Calibration', note: 'Camera model' },
  { id: 'demo', label: 'Presentation', note: 'Demo Day mode' },
]

const LazyPointCloudViewer = lazy(() => import('./components/PointCloudViewer'))

export default function App() {
  const initialPage = window.location.hash.slice(1) as Page
  const [storyChapter, setStoryChapter] = useState(0)
  const [page, setPage] = useState<Page>(NAV_ITEMS.some((item) => item.id === initialPage) ? initialPage : 'dashboard')
  const [health, setHealth] = useState<Health | null>(null)
  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [runs, setRuns] = useState<RunSummary[]>([])
  const [experiments, setExperiments] = useState<Experiments | null>(null)
  const [calibration, setCalibration] = useState<Calibration | null>(null)
  const [selectedRun, setSelectedRun] = useState('')
  const [detail, setDetail] = useState<RunDetail | null>(null)
  const [loadingRun, setLoadingRun] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const loadRuns = useCallback(async (preferred?: string) => {
    const nextRuns = await api.runs()
    setRuns(nextRuns)
    const successful = nextRuns.filter((run) => run.status === 'PASS')
    setSelectedRun((current) => preferred || current || successful[0]?.run_id || '')
  }, [])

  useEffect(() => {
    let active = true
    Promise.all([api.health(), api.datasets(), api.runs(), api.experiments(), api.calibration()])
      .then(([nextHealth, nextDatasets, nextRuns, nextExperiments, nextCalibration]) => {
        if (!active) return
        setHealth(nextHealth)
        setDatasets(nextDatasets)
        setRuns(nextRuns)
        setExperiments(nextExperiments)
        setCalibration(nextCalibration)
        setSelectedRun(nextRuns.find((run) => run.status === 'PASS')?.run_id || '')
      })
      .catch((reason: unknown) => active && setError(errorMessage(reason)))
    return () => { active = false }
  }, [])

  useEffect(() => {
    const handleHashChange = () => {
      const next = window.location.hash.slice(1) as Page
      if (NAV_ITEMS.some((item) => item.id === next)) setPage(next)
    }
    window.addEventListener('hashchange', handleHashChange)
    return () => window.removeEventListener('hashchange', handleHashChange)
  }, [])

  const navigate = (next: Page) => {
    window.location.hash = next
    setPage(next)
  }

  useEffect(() => {
    if (!selectedRun) {
      setDetail(null)
      return
    }
    let active = true
    setLoadingRun(true)
    api.run(selectedRun)
      .then((next) => active && setDetail(next))
      .catch((reason: unknown) => active && setError(errorMessage(reason)))
      .finally(() => active && setLoadingRun(false))
    return () => { active = false }
  }, [selectedRun])

  const selectedDataset = datasets.find((dataset) => dataset.id === detail?.metrics.dataset)
  const successfulRuns = runs.filter((run) => run.status === 'PASS')
  const storyProps = { detail, dataset: selectedDataset, runs, experiments, onRunChange: setSelectedRun, chapter: storyChapter, onChapterChange: setStoryChapter, onReconstruct: () => navigate('reconstruction') }

  return (
    <div className={`app-shell ${page === 'demo' ? 'demo-shell' : ''}`}>
      <a className="skip-link" href="#main-content">Skip to main content</a>
      {page !== 'demo' && (
        <aside className="sidebar">
          <div className="brand-block">
            <div className="brand-mark" aria-hidden="true"><span /><span /><span /></div>
            <div><strong>Dense Scene</strong><span>3D Reconstruction</span></div>
          </div>
          <nav aria-label="Primary navigation">
            {NAV_ITEMS.map((item) => (
              <a key={item.id} href={`#${item.id}`} className={page === item.id ? 'active' : ''} aria-current={page === item.id ? 'page' : undefined}>
                <span className="nav-index">{String(NAV_ITEMS.indexOf(item) + 1).padStart(2, '0')}</span>
                <span><strong>{item.label}</strong><small>{item.note}</small></span>
              </a>
            ))}
          </nav>
          <div className="run-control">
            <label htmlFor="global-run">Selected successful run</label>
            <select id="global-run" value={selectedRun} onChange={(event) => setSelectedRun(event.target.value)}>
              {successfulRuns.map((run) => <option key={run.run_id} value={run.run_id}>{run.run_id} · {run.input_images} images</option>)}
            </select>
            <span>{detail?.summary.backend || 'No reconstruction backend'}</span>
          </div>
        </aside>
      )}

      <main className="main-column" id="main-content">
        <header className="topbar">
          <div>
            <strong>Dense Scene 3D Reconstruction and Modeling</strong>
            <span>Computer vision / Multi-view reconstruction</span>
          </div>
          <div className="system-status"><span className={health?.status === 'ready' ? 'status-dot ready' : 'status-dot'} />{health?.status === 'ready' ? 'System ready' : 'Connecting'}</div>
        </header>

        {error && <div className="global-error" role="alert"><span>{error}</span><button type="button" onClick={() => setError(null)}>Dismiss</button></div>}
        {loadingRun && <div className="loading-line" aria-label="Loading selected run" />}

        {page === 'dashboard' && <StoryStage key={selectedRun} {...storyProps} presentation={false} onPresentationChange={() => navigate('demo')} />}
        {page === 'reconstruction' && <ReconstructionFlow datasets={datasets} runs={runs} onCompleted={loadRuns} onStory={() => { setStoryChapter(0); navigate('dashboard') }} />}
        {page === 'viewer' && <ViewerPage detail={detail} />}
        {page === 'experiments' && <ExperimentsPage experiments={experiments} />}
        {page === 'calibration' && <CalibrationPage calibration={calibration} />}
        {page === 'demo' && <StoryStage key={selectedRun} {...storyProps} presentation onPresentationChange={() => navigate('dashboard')} />}
      </main>
    </div>
  )
}

function ViewerPage({ detail }: { detail: RunDetail | null }) {
  const [kind, setKind] = useState<'sparse' | 'raw_dense' | 'processed_dense'>('processed_dense')
  const artifact = detail?.artifacts.point_clouds[kind]
  const labels = { sparse: 'Sparse point cloud', raw_dense: 'Raw dense point cloud', processed_dense: 'Processed dense point cloud' }
  return (
    <div className="page viewer-page">
      <PageHeading title="3D geometry viewer" subtitle="Inspect precomputed reconstruction outputs without modifying the original PLY files." actions={
        <div className="segmented-control" aria-label="Point cloud type">
          {(Object.keys(labels) as Array<keyof typeof labels>).map((key) => <button key={key} type="button" className={kind === key ? 'active' : ''} onClick={() => setKind(key)}>{labels[key].replace(' point cloud', '')}</button>)}
        </div>
      } />
      {!detail ? <Empty title="No successful reconstruction run found." body="The viewer needs a completed run with a PLY point cloud." /> : !artifact?.exists ? <Empty title={`${labels[kind]} is missing.`} body="Select another geometry type or reconstruction run." /> : (
        <>
          <Viewer url={artifact.preview_url} fallbackUrl={detail.artifacts.dense_preview?.url} label={labels[kind]} originalPoints={artifact.original_points} runId={detail.summary.run_id} />
          <div className="viewer-info-grid">
            <Metric label="File" value={artifact.file} />
            <Metric label="Original points" value={integer(artifact.original_points)} />
            <Metric label="File size" value={bytes(artifact.size_bytes)} />
            <Metric label="Run ID" value={detail.summary.run_id} />
            <Metric label="Bounds min" value={vector(detail.metrics.bounds_min)} />
            <Metric label="Bounds max" value={vector(detail.metrics.bounds_max)} />
          </div>
        </>
      )}
    </div>
  )
}

function ExperimentsPage({ experiments }: { experiments: Experiments | null }) {
  const rows = experiments?.image_count || []
  return (
    <div className="page experiments-page">
      <PageHeading title="Measured experiments" subtitle="Charts are rendered from the existing JSON experiment records—no synthetic values." />
      {!rows.length ? <Empty title="No experiment results are available." body="Run the image-count and feature-comparison experiments first." /> : (
        <>
          <div className="chart-grid">
            <section className="panel chart-panel"><h2>Images vs sparse points</h2><p>Feature structure grows with additional registered views.</p><LineChart data={rows.map((row) => ({ x: row.input_images, y: row.sparse_points }))} xLabel="Input images" yLabel="Sparse points" /></section>
            <section className="panel chart-panel"><h2>Images vs dense points</h2><p>Raw OpenMVS point count before Open3D processing.</p><LineChart data={rows.map((row) => ({ x: row.input_images, y: row.raw_dense_points }))} xLabel="Input images" yLabel="Dense points" /></section>
            <section className="panel chart-panel"><h2>Images vs total runtime</h2><p>End-to-end runtime on the verified local environment.</p><LineChart data={rows.map((row) => ({ x: row.input_images, y: row.total_runtime }))} xLabel="Input images" yLabel="Runtime (seconds)" formatY={(value) => `${Math.round(value)}s`} /></section>
            <section className="panel experiment-ledger"><h2>Image-count records</h2><div className="table-wrap"><table><thead><tr><th>Images</th><th>Registered</th><th>Sparse</th><th>Dense</th><th>Runtime</th><th>Status</th></tr></thead><tbody>{rows.map((row) => <tr key={row.experiment_id}><td>{row.input_images}</td><td>{row.registered_images} / {row.input_images}</td><td>{integer(row.sparse_points)}</td><td>{integer(row.raw_dense_points)}</td><td>{seconds(row.total_runtime)}</td><td><StatusBadge status={row.status} /></td></tr>)}</tbody></table></div></section>
          </div>
          <section className="panel feature-comparison">
            <div className="section-heading"><div><h2>SIFT vs ORB</h2><p>Mean values across five verified adjacent image pairs.</p></div><span className="mono">Real Gerrard Hall results</span></div>
            <div className="method-comparison">{experiments?.feature_summary.map((method) => <div key={method.method} className="method-column"><h3>{method.method}</h3><Metric label="Mean keypoints" value={decimal(method.keypoints, 0)} /><Metric label="Good matches" value={decimal(method.good_matches, 1)} /><Metric label="Mean inliers" value={decimal(method.inliers, 1)} /><Metric label="Inlier ratio" value={percent(method.inlier_ratio)} /><Metric label="Runtime" value={seconds(method.runtime_seconds, 4)} /></div>)}</div>
          </section>
        </>
      )}
    </div>
  )
}

function CalibrationPage({ calibration }: { calibration: Calibration | null }) {
  return (
    <div className="page calibration-page">
      <PageHeading title="Camera calibration" subtitle="Selected OpenCV camera model and held-out validation evidence." />
      {!calibration || calibration.status === 'NOT TESTED' ? <Empty title="Calibration has not been tested." body={calibration?.message || 'Add chessboard images and run the calibration tool.'} /> : (
        <div className="calibration-grid">
          <section className="panel calibration-summary">
            <div className="section-heading"><div><h2>Calibration status</h2><p>{calibration.source_type}</p></div><StatusBadge status={calibration.status} /></div>
            <Metric label="Tool" value={calibration.tool_status || '—'} />
            <Metric label="Real smartphone calibration" value={calibration.real_smartphone_status || 'NOT TESTED'} />
            <Metric label="Selected model" value={calibration.selected_model || '—'} />
            <Metric label="Validation error" value={calibration.reprojection_error === undefined ? '—' : `${calibration.reprojection_error.toFixed(3)} px`} accent />
            <Metric label="Training images" value={integer(calibration.training_images)} />
            <Metric label="Validation images" value={integer(calibration.validation_images)} />
            <Metric label="Failed images" value={integer(calibration.failed_images?.length || 0)} />
            <p className="file-reference">Evidence: {calibration.result_file}</p>
          </section>
          <section className="panel matrix-panel"><h2>Camera matrix</h2><Matrix values={calibration.camera_matrix} /><h2>Distortion coefficients</h2><div className="coefficient-row">{calibration.distortion_coefficients?.map((value, index) => <span key={index}>{value.toFixed(6)}</span>)}</div><p>Image size: {calibration.image_size?.join(' × ') || 'Unavailable'}</p></section>
        </div>
      )}
    </div>
  )
}

function Viewer(props: ComponentProps<typeof LazyPointCloudViewer>) {
  return <Suspense fallback={<div className="viewer-suspense">Loading 3D viewer…</div>}><LazyPointCloudViewer {...props} /></Suspense>
}

function PageHeading({ title, subtitle, actions }: { title: string; subtitle: string; actions?: ReactNode }) {
  return <div className="page-heading"><div><h1>{title}</h1><p>{subtitle}</p></div>{actions}</div>
}

function Metric({ label, value, accent = false }: { label: string; value: string; accent?: boolean }) {
  return <div className={`metric-row ${accent ? 'accent' : ''}`}><span>{label}</span><strong>{value}</strong></div>
}

function StatusBadge({ status }: { status: string }) {
  const normalized = status.toLowerCase().replaceAll(' ', '-')
  return <span className={`status-badge ${normalized}`}><i aria-hidden="true" />{status}</span>
}

function Empty({ title, body }: { title: string; body: string }) {
  return <section className="empty-state"><div className="empty-geometry" aria-hidden="true"><span /><span /><span /></div><h2>{title}</h2><p>{body}</p></section>
}

function Matrix({ values }: { values?: number[][] }) {
  if (!values?.length) return <p className="empty-copy">Camera matrix is unavailable.</p>
  return <div className="matrix" aria-label="Camera matrix">{values.flatMap((row, rowIndex) => row.map((value, columnIndex) => <span key={`${rowIndex}-${columnIndex}`}>{value.toFixed(4)}</span>))}</div>
}

function integer(value: number | null | undefined) { return value === null || value === undefined ? '—' : new Intl.NumberFormat('en-US').format(Math.round(value)) }
function decimal(value: number | null | undefined, digits = 2) { return value === null || value === undefined ? '—' : value.toFixed(digits) }
function percent(value: number | null | undefined) { return value === null || value === undefined ? '—' : `${(value * 100).toFixed(value === 1 ? 0 : 1)}%` }
function seconds(value: number | null | undefined, digits = 2) { return value === null || value === undefined ? '—' : `${value.toFixed(digits)} s` }
function vector(value: number[] | undefined) { return value?.length ? value.map((entry) => entry.toFixed(3)).join(', ') : '—' }
function bytes(value: number | null | undefined) { if (value === null || value === undefined) return '—'; const units = ['B', 'KB', 'MB', 'GB']; let amount = value; let index = 0; while (amount >= 1024 && index < units.length - 1) { amount /= 1024; index += 1 } return `${amount.toFixed(index ? 1 : 0)} ${units[index]}` }
function errorMessage(reason: unknown) { return reason instanceof Error ? reason.message : String(reason) }
