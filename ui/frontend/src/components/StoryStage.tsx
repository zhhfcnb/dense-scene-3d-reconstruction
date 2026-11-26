import { lazy, Suspense, useMemo, useState } from 'react'
import type { KeyboardEvent } from 'react'
import { LineChart } from './LineChart'
import { cameraPreset, createCameraLink, referenceFrame } from './cameraLink'
import type { Dataset, Experiments, RunDetail, RunSummary } from '../types'

const CloudViewer = lazy(() => import('./PointCloudViewer'))
const chapters = [
  { name: 'Input images', title: 'One scene. Many perspectives.', copy: 'Overlapping photographs capture the same scene from different positions. These shared details are the starting point for recovering depth.' },
  { name: 'Feature matching', title: 'Find the same detail twice.', copy: 'Local features connect different views. Geometric verification rejects inconsistent matches before reconstruction begins.' },
  { name: 'Sparse structure', title: 'Recover the spatial skeleton.', copy: 'COLMAP estimates camera poses and triangulates shared feature tracks. The result is a sparse structure of the scene.' },
  { name: 'Dense surface', title: 'Bring the surfaces into view.', copy: 'Multi-view stereo recovers denser surface detail. Open3D then filters and downsamples the raw cloud for inspection.' },
  { name: 'Compare in 3D', title: 'What does dense reconstruction add?', copy: 'Explore the same scene from the same viewpoint. Move either model to see how sparse features become a denser surface representation.' },
  { name: 'Experiments', title: 'More views. Measured changes.', copy: 'Explore the existing controlled image-count experiment. Each result comes from a completed run, with its own recorded geometry and runtime.' },
]

interface Props {
  detail: RunDetail | null
  dataset?: Dataset
  runs: RunSummary[]
  experiments: Experiments | null
  presentation: boolean
  chapter: number
  onChapterChange: (index: number) => void
  onRunChange: (id: string) => void
  onPresentationChange: () => void
  onReconstruct: () => void
}

export default function StoryStage({ detail, dataset, runs, experiments, presentation, onRunChange, onPresentationChange, onReconstruct, chapter, onChapterChange: setChapter }: Props) {
  const [sampleIndex, setSampleIndex] = useState(0)
  const [method, setMethod] = useState<'sift' | 'orb'>('sift')
  const [denseKind, setDenseKind] = useState<'raw_dense' | 'processed_dense'>('processed_dense')
  const [experimentIndex, setExperimentIndex] = useState(0)
  const metrics = detail?.metrics
  const datasetName = dataset?.name || (detail?.summary.dataset.startsWith('uploaded_') ? 'Uploaded RGB scene' : detail?.summary.dataset)
  const samples = detail?.artifacts.input_samples || []
  const sample = samples[sampleIndex] || samples[0]
  const feature = detail?.artifacts.features.find((item) => item.name.toLowerCase().startsWith(method))
  const stats = method === 'sift' ? metrics?.sift_feature_stats : metrics?.orb_feature_stats
  const reference = useMemo(() => referenceFrame(metrics?.bounds_min, metrics?.bounds_max), [metrics?.bounds_min, metrics?.bounds_max])
  const records = experiments?.image_count.filter((row) => row.status === 'PASS') || []
  const experiment = records[experimentIndex] || records[0]
  const current = chapters[chapter]

  const handleKeys = (event: KeyboardEvent<HTMLElement>) => {
    if (!(event.target instanceof HTMLElement) || !event.target.closest('.chapter-button')) return
    const direction = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0
    if (!direction) return
    event.preventDefault()
    const next = Math.max(0, Math.min(chapters.length - 1, chapter + direction))
    setChapter(next)
    event.currentTarget.querySelectorAll<HTMLButtonElement>('.chapter-button')[next]?.focus()
  }

  return (
    <div className={'story-page ' + (presentation ? 'story-presentation' : '')}>
      <header className="story-header">
        <div className="story-project"><span className="story-symbol" aria-hidden="true">◈</span><div><strong>Dense Scene</strong><span>From photographs to spatial structure</span></div></div>
        <div className="story-run-picker"><label htmlFor="story-run">Successful run</label><select id="story-run" name="story_run" autoComplete="off" value={detail?.summary.run_id || ''} onChange={(event) => onRunChange(event.target.value)}>{!detail && <option value="">Select a run</option>}{runs.filter((run) => run.status === 'PASS').map((run) => <option key={run.run_id} value={run.run_id}>{run.run_id} / {run.input_images} images</option>)}</select></div>
        <div className="story-header-actions">{!presentation && <button className="primary-button" type="button" onClick={onReconstruct}>Create a reconstruction</button>}<button className="quiet-button" type="button" onClick={onPresentationChange}>{presentation ? 'Exit presentation' : 'Present this story'}</button></div>
      </header>

      {!detail ? <div className="story-empty" role="status"><h1>No successful run is available.</h1><p>Select an existing run or use Reconstruction to generate a result.</p></div> : (
        <>
          <div className="story-context"><span>{datasetName}</span><span>Run {detail.summary.run_id}</span><span className="recorded-label">Precomputed results</span></div>
          <nav className="story-chapters" aria-label="Story chapters" onKeyDown={handleKeys}>{chapters.map((item, index) => <button type="button" key={item.name} className={'chapter-button ' + (chapter === index ? 'selected' : '')} aria-current={chapter === index ? 'step' : undefined} onClick={() => setChapter(index)}><span>{String(index + 1).padStart(2, '0')}</span><strong>{item.name}</strong><span className="chapter-marker" aria-hidden="true">{chapter === index ? '●' : '○'}</span></button>)}</nav>
          <section className={'story-scene ' + (chapter >= 4 ? 'story-scene-wide' : '')} aria-label={current.name}>
            <div className="story-narrative" aria-live="polite">
              <div className="chapter-position">Chapter {String(chapter + 1).padStart(2, '0')} / {String(chapters.length).padStart(2, '0')}</div>
              <h1>{current.title}</h1><p>{current.copy}</p>
              {chapter === 0 && <><StoryFact value={number(metrics?.input_images)} label="images in this reconstruction" /><span className="story-caption">Samples below are undistorted copies saved with this run.</span></>}
              {chapter === 1 && <><StoryFact value={number(stats?.inliers)} label={`${method.toUpperCase()} geometric inliers in this image pair`} /><div className="story-mini-facts"><span>Keypoints <strong>{number(stats?.keypoints_a)} / {number(stats?.keypoints_b)}</strong></span><span>Filtered matches <strong>{number(stats?.filtered_matches)}</strong></span><span>Inlier ratio <strong>{ratio(stats?.inlier_ratio)}</strong></span><span>Pair runtime <strong>{seconds(stats?.runtime_seconds)}</strong></span></div></>}
              {chapter === 2 && <><StoryFact value={number(metrics?.sparse_points)} label="triangulated sparse points" /><span className="story-caption">{number(metrics?.registered_images)} / {number(metrics?.input_images)} images registered · {ratio(metrics?.registration_rate)} registration</span></>}
              {chapter === 3 && <><StoryFact value={number(denseKind === 'raw_dense' ? metrics?.dense_points : metrics?.processed_dense_points)} label={denseKind === 'raw_dense' ? 'raw dense points' : 'processed dense points'} /><span className="story-caption">{metrics?.dense_backend || 'Dense backend unavailable'}. Filtering reduces point count; point count alone is not an accuracy measure.</span></>}
              {chapter < 4 && <button className="quiet-button story-advance" type="button" onClick={() => setChapter(chapter + 1)}>Next: {chapters[chapter + 1].name} <span aria-hidden="true">→</span></button>}
            </div>

            <div className="story-evidence">
              {chapter === 0 && <div className="story-image-evidence"><div className="evidence-heading"><span>Input evidence</span><span>{sample?.name || 'No saved image samples'}</span></div>{sample ? <img className="story-photo" src={sample.url} alt={'Run image ' + sample.name} width="640" height="420" fetchPriority="high" /> : <div className="story-media-empty">This run has no saved input image samples. The full dataset is available from Reconstruction.</div>}<div className="story-filmstrip" aria-label="Choose an input image">{samples.map((item, index) => <button type="button" key={item.url} aria-label={'View ' + item.name} aria-pressed={sample === item} onClick={() => setSampleIndex(index)}><img src={item.url} alt="" width="160" height="105" loading="lazy" /><span>{index + 1}</span></button>)}</div></div>}
              {chapter === 1 && <div className="story-image-evidence"><div className="evidence-heading"><span>Geometrically verified matches</span><div className="segmented-control" aria-label="Feature method">{(['sift', 'orb'] as const).map((name) => <button type="button" key={name} aria-pressed={method === name} className={method === name ? 'active' : ''} onClick={() => setMethod(name)}>{name.toUpperCase()}</button>)}</div></div>{feature ? <img className="story-photo story-match-image" src={feature.url} alt={method.toUpperCase() + ' RANSAC inlier matches'} width="1280" height="720" /> : <div className="story-media-empty">No {method.toUpperCase()} matching visualization is saved for this run.</div>}<div className="evidence-caption">{stats ? `${stats.image_a} / ${stats.image_b}. Lines show a subset of verified matches.` : 'Feature statistics are unavailable.'}</div></div>}
              {(chapter === 2 || chapter === 3) && <><div className="evidence-heading"><span>{chapter === 2 ? 'COLMAP / Structure from Motion' : 'Multi-view stereo / point-cloud processing'}</span>{chapter === 3 && <div className="segmented-control" aria-label="Dense processing stage"><button type="button" aria-pressed={denseKind === 'raw_dense'} className={denseKind === 'raw_dense' ? 'active' : ''} onClick={() => setDenseKind('raw_dense')}>Raw dense</button><button type="button" aria-pressed={denseKind === 'processed_dense'} className={denseKind === 'processed_dense' ? 'active' : ''} onClick={() => setDenseKind('processed_dense')}>Processed</button></div>}</div><Suspense fallback={<ViewerLoading />}><CloudViewer key={chapter === 2 ? 'sparse' : denseKind} url={detail.artifacts.point_clouds[chapter === 2 ? 'sparse' : denseKind].preview_url} fallbackUrl={(chapter === 2 ? detail.artifacts.sparse_preview : detail.artifacts.dense_preview)?.url} label={chapter === 2 ? 'Sparse structure' : denseKind === 'raw_dense' ? 'Raw dense surface' : 'Processed dense surface'} originalPoints={chapter === 2 ? metrics?.sparse_points : denseKind === 'raw_dense' ? metrics?.dense_points : metrics?.processed_dense_points} runId={detail.summary.run_id} reference={reference} /></Suspense></>}
              {chapter === 4 && <ComparisonStage key={detail.summary.run_id} detail={detail} />}
              {chapter === 5 && <div className="story-experiments"><div className="evidence-heading"><span>Recorded image-count experiments</span><span>Gerrard Hall</span></div>{records.length ? <><div className="experiment-choices" aria-label="Choose an existing experiment">{records.map((row, index) => <button type="button" className={experiment === row ? 'active' : ''} key={row.run_id} aria-pressed={experiment === row} onClick={() => setExperimentIndex(index)}>{row.input_images} images</button>)}</div><div className="experiment-selected" aria-live="polite"><StoryFact value={number(experiment?.raw_dense_points)} label="raw dense points" /><StoryFact value={seconds(experiment?.total_runtime)} label="total runtime" /><StoryFact value={ratio(experiment?.registration_rate)} label="registration rate" /></div><LineChart data={records.map((row) => ({ x: row.input_images, y: row.raw_dense_points }))} xLabel="Input images" yLabel="Raw dense points" /><p className="evidence-caption">Selected evidence: {experiment?.run_id}. Changing this selection displays an existing experiment; it does not run a new reconstruction.</p></> : <div className="story-media-empty">No completed image-count experiments are available.</div>}</div>}
            </div>
          </section>

          <div className="story-footer"><span>Explore saved evidence. Reconstruction never starts from this story.</span><span>{number(metrics?.registered_images)} / {number(metrics?.input_images)} registered <i aria-hidden="true">·</i> {seconds(metrics?.total_runtime_seconds)} total</span></div>
          <details className="story-details"><summary>Run details and backend notes</summary><dl><dt>Dataset</dt><dd>{detail.summary.dataset}</dd><dt>Preset</dt><dd>{detail.summary.preset}</dd><dt>Dense backend</dt><dd>{metrics?.dense_backend || 'Not recorded'}</dd><dt>Raw dense points</dt><dd>{number(metrics?.dense_points)}</dd><dt>Processed points</dt><dd>{number(metrics?.processed_dense_points)}</dd></dl>{metrics?.warnings?.map((warning) => <p key={warning}>{warning}</p>)}</details>
        </>
      )}
    </div>
  )
}

function ComparisonStage({ detail }: { detail: RunDetail }) {
  const link = useMemo(() => createCameraLink(), [])
  const metrics = detail.metrics
  const reference = useMemo(() => referenceFrame(metrics.bounds_min, metrics.bounds_max), [metrics.bounds_min, metrics.bounds_max])
  const [pointSize, setPointSize] = useState(2)
  if (!reference) return <div className="story-media-empty">Shared scene bounds are missing for this run. Choose another run to compare aligned geometry.</div>
  if (!detail.artifacts.point_clouds.sparse.exists || !detail.artifacts.point_clouds.processed_dense.exists) return <div className="story-media-empty">Both sparse and processed dense PLY files are needed for this comparison. Choose a completed dense run.</div>
  return (
    <div className="comparison-lab">
      <div className="comparison-toolbar"><span className="linked-status"><span aria-hidden="true">↔</span> Views linked</span><div className="comparison-presets" aria-label="Shared camera views">{(['overview', 'front', 'top'] as const).map((view) => <button className="quiet-button" type="button" key={view} onClick={() => link.publish(cameraPreset(reference.radius, view))}>{view === 'overview' ? 'Reset both views' : view === 'front' ? 'Front view' : 'Top view'}</button>)}</div><label htmlFor="comparison-size">Point size <output>{pointSize.toFixed(1)} px</output><input id="comparison-size" type="range" min="1" max="4" step="0.5" value={pointSize} onChange={(event) => setPointSize(Number(event.target.value))} /></label></div>
      <div className="comparison-views">{(['sparse', 'processed_dense'] as const).map((kind) => { const cloud = detail.artifacts.point_clouds[kind]; return <div className="comparison-column" key={kind}><div className="comparison-label"><div><span>{kind === 'sparse' ? 'COLMAP / Sparse' : 'OpenMVS + Open3D / Dense'}</span><h2>{number(cloud.original_points)} points</h2></div><span>{kind === 'sparse' ? 'Feature structure' : 'Filtered surface detail'}</span></div><Suspense fallback={<ViewerLoading />}><CloudViewer url={cloud.preview_url} fallbackUrl={(kind === 'sparse' ? detail.artifacts.sparse_preview : detail.artifacts.dense_preview)?.url} label={kind === 'sparse' ? 'Sparse comparison' : 'Dense comparison'} originalPoints={cloud.original_points} runId={detail.summary.run_id} reference={reference} cameraLink={link} pointSize={pointSize} /></Suspense></div> })}</div>
      <p className="comparison-note">Drag either view to rotate both. Right-drag to pan; scroll to zoom. Focus a viewer for arrow-key rotation, Shift + left/right panning, and +/− zoom. Point size changes display only. Both clouds use the same world center and scale.</p>
    </div>
  )
}
function StoryFact({ value, label }: { value: string; label: string }) { return <div className="story-fact"><strong>{value}</strong><span>{label}</span></div> }
function ViewerLoading() { return <div className="viewer-suspense" role="status">Loading 3D viewer…</div> }
function number(value?: number | null) { return value == null ? 'Not recorded' : new Intl.NumberFormat('en-US').format(value) }
function ratio(value?: number) { return value === undefined ? 'Not recorded' : new Intl.NumberFormat('en', { style: 'percent', maximumFractionDigits: 1 }).format(value) }
function seconds(value?: number) { return value === undefined ? 'Not recorded' : new Intl.NumberFormat('en', { maximumFractionDigits: 2 }).format(value) + ' s' }
