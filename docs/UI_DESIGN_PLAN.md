# Demo UI Design Plan

## Interactive reconstruction launch revision

Keep the English Story Stage and synchronized comparison in one visual system. Strengthen its technical identity with a deep-blue canvas (`#08121E`), instrument surfaces (`#101F30`), cyan (`#57D9F5`), cool white (`#ECF6FF`), muted blue (`#9DB4C8`) and mint (`#80E4BE`). Use fine spatial grid lines, corner registration marks, compact numeric labels and restrained focus glow. All type remains local system sans/mono; 8 px rhythm, 24 px gutters. The point cloud is still the dominant visual.

Add a complete Capture → Process → Explore workflow in the Reconstruction page, linked from the homepage. New photos are uploaded to a unique ignored local session, validated before launching the existing pipeline, and processed through its real stage events. The processing display uses stage counts and elapsed time, not a made-up ETA or percentage. Failures retain logs and an actionable error. Saved results have an explicit load path; loading saved results never pretends to rerun SfM/MVS. On success the user reaches the interactive processed dense point cloud, can change point display size, rotate/pan/zoom/reset, and open the matching story.

Self-review: sci-fi decoration alone would not improve understanding. The grid establishes spatial context, registration marks frame the evidence, and stage indicators encode real work. No decorative flicker, automatic spinning, fake training indicators or guaranteed reconstruction quality is introduced.

## Demo Day revision

Approved direction: Story Stage as the default home page, with a synchronized Comparison Lab as the final chapter. All interface text is English. Both use one palette: background `#101822`, panel `#192432`, text `#F4F6F9`, cyan `#58C8ED`, mint `#78D6B8`, and muted `#B6C1CE`; local system sans titles and monospace measured values; 8 px spacing rhythm and 24 px gutters.

Layout: a compact project/run header, ordered chapter buttons above the evidence, a left-aligned chapter title and one short explanation, and a dominant evidence viewer. Compare is a wider evidence stage with two equally sized views, shared camera controls, and the same surfaces, buttons, and type scale. Presentation mode removes utility navigation while retaining the run selector and chapter navigation. Screenshot review moved the chapter rail from a bottom dock into normal document flow to keep viewer controls unobstructed.

```text
Project / selected successful run                    Presentation
Input images | Feature matching | Sparse | Dense | Compare
Chapter title + explanation | interactive evidence
```

Design review: matching colors alone would not address weak interactivity. Chapters therefore replace the actual evidence instead of only updating a caption. Comparison uses shared world bounds and camera state so the same physical scene remains aligned while rotating, panning, zooming, and resetting. Run-specific image samples avoid showing unused dataset photos as run evidence. Display point-size controls are explicitly separate from reconstruction quality. All results remain precomputed and accurately labelled.

## Product and audience

This is a local university computer-vision demonstration console. Its primary job is to make one real reconstruction run easy to explain on a laptop or projector: input imagery, feature evidence, sparse geometry, dense geometry, and measured results. It is not a commercial analytics product.

## Visual direction

The interface is a **reconstruction observatory**: a quiet technical frame around the point cloud. The main visual is always scientific evidence from the project—not decorative artwork or oversized KPI cards. Thin structural rules, compact measurement rows, and a sequential pipeline rail borrow from imaging and photogrammetry tools without imitating a generic admin dashboard.

### Color tokens

| Token | Value | Use |
|---|---|---|
| Night field | `#0B0F14` | App background and viewer void |
| Instrument panel | `#111820` | Navigation and primary surfaces |
| Raised panel | `#17222D` | Selected controls and secondary surfaces |
| Reconstruction cyan | `#43B5E8` | Active navigation, point-cloud context, focus |
| Geometry mint | `#46D6B0` | Completed pipeline stages and success |
| Signal amber | `#E8B84A` | Warnings and running states |
| Fault coral | `#EF6670` | Errors only |
| Primary text | `#F3F7FA` | Titles and important values |
| Secondary text | `#AAB8C5` | Labels and explanatory copy |

### Typography

- UI and prose: the local system sans stack (`-apple-system`, `BlinkMacSystemFont`, `Segoe UI`, sans-serif) for offline reliability and projector legibility.
- Measurements and identifiers: the local system monospace stack (`SFMono-Regular`, `Menlo`, `Consolas`, monospace).
- Titles are sentence case. Labels are not artificially tracked or forced to uppercase.
- Values use tabular numerals. Body line length stays under approximately 78 characters.

### Spacing and shape

- Base unit: 4 px; primary rhythm: 8 / 12 / 16 / 24 / 32 px.
- Corners: 4–8 px, varied by hierarchy rather than a universal rounded-card style.
- Borders provide structure; shadows and gradients are avoided.
- Data density is intentionally moderate so 1440 × 900 shows the viewer, metrics, and pipeline without scrolling past a decorative hero.

## Information hierarchy

1. Selected successful run and system readiness.
2. Interactive processed dense point cloud.
3. Pipeline stage evidence and reconstruction metrics.
4. Feature and sparse previews.
5. Experiments, calibration, logs, and explicit run controls.

## Navigation

- Dashboard
- Reconstruction
- 3D Viewer
- Experiments
- Calibration
- Demo Mode

The selected run is global. Changing it updates metrics, artifacts, logs, and the 3D viewer together.

## Desktop layout

```text
┌───────────────────────────────────────────────────────────────────────┐
│ Project identity            selected run / backend      system ready │
├──────────────┬────────────────────────────────────────────────────────┤
│ Dashboard    │ page title + compact context/actions                   │
│ Reconstruct  ├───────────────────────────────┬────────────────────────┤
│ 3D Viewer    │                               │ measured run facts     │
│ Experiments  │       reconstruction          │ and pipeline stages    │
│ Calibration  │       evidence / viewer       │                        │
│ Demo Mode    │                               │                        │
│              ├───────────────────────────────┴────────────────────────┤
│ run selector │ supporting previews, logs, experiments                │
└──────────────┴────────────────────────────────────────────────────────┘
```

Alignment is predominantly left-aligned. Numeric values are aligned by their tabular figures. At narrower widths the secondary rail moves below the primary content; the navigation becomes a horizontal scrollable strip rather than disappearing.

## Dashboard

- Large reconstruction preview or live 3D view is the hero.
- Metrics use a two-column measurement ledger rather than isolated oversized cards.
- The pipeline is a numbered, clickable sequence because it represents a real ordered process.
- Dataset thumbnails provide concrete input evidence without loading every source image.

## Demo Mode

Demo Mode hides run controls and development navigation, retains a compact top bar, and follows one vertical story:

1. Input RGB images
2. Feature matching
3. Camera pose and SfM
4. Sparse reconstruction
5. Dense reconstruction
6. Interactive processed point cloud
7. Experiment highlights

The point-cloud viewer remains the largest region. Precomputed successful output is always used; no reconstruction starts from Demo Mode.

## Interaction and motion

- User-triggered state changes may use 120–180 ms color or opacity transitions.
- No repeated entrance animations or decorative motion.
- Viewer controls always include reset, fullscreen, and a clear static-image fallback.
- Focus rings are visible in reconstruction cyan; all controls are keyboard reachable.
- Reduced-motion preference removes smooth transitions.

## Design self-review

The first draft risked becoming a conventional dark SaaS dashboard with uniform metric cards. It was revised so that the point cloud is the dominant surface, metrics form a compact scientific ledger, and the pipeline is an evidence-linked sequence. The selected accent colors now encode reconstruction state rather than decorate containers. This makes the design specific to photogrammetry and suitable for a live technical explanation.
