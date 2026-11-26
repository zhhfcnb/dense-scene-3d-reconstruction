# Demo UI Design and Accessibility Audit

## 2026-11-24 input-to-result revision

The shared visual system now uses a subtle spatial grid, blue instrument surfaces, thin cyan registration marks and optional 3D axes/ground guides. The English input → processing → result flow is reachable from Story stage and Reconstruction. Motion is restricted to the indeterminate processing activity indicator and is disabled under reduced-motion preferences.

Actual browser checks: saved-result loading, local file picker, selected-image thumbnails, insufficient-image disabled action, 30-image upload, real reconstruction stage changes, live task recovery after refresh, automatic result display, viewer keyboard controls, grid toggle, point size, and handoff to the correct uploaded-scene story. Browser checks at 1440×900 and 500×900 showed no horizontal overflow. No console errors/warnings were observed.

Upload validation and pipeline completion are server-checked. Each upload session is isolated, filenames are path-checked, invalid/oversize files are rejected, and incomplete temporary files are removed. The processed result file must exist and metrics must report PASS before the UI job reports success. Original and displayed point counts remain separately labelled. Saved results are explicitly labelled and never shown as newly computed.

The real uploaded-image smoke run was `20261124T204444Z`. Inputs were existing public Gerrard Hall image copies, not a new smartphone dataset. Fullscreen API failure and forced WebGL context loss were not retested. No accuracy or mesh-completeness guarantee is made.

## Demo Day revision

Reviewed the revised StoryStage, PointCloudViewer, cameraLink and shared styles against the current Web Interface Guidelines and actual browser output.

- `ui/frontend/src/components/StoryStage.tsx` — fixed: run select labelled, named and non-auth autocomplete disabled; source images restricted to the selected run; missing geometry has an actionable state.
- `ui/frontend/src/components/PointCloudViewer.tsx` — fixed: stale PLY loads cancelled; linked camera state includes pan, rotation, zoom and reset; fallback message persists on viewer failure; exact displayed count is disclosed.
- `ui/frontend/src/story.css` — fixed: desktop canvas intrinsic sizing constrained; shared colors and controls in both modes; chapter navigation placed above the evidence in normal document flow after screenshot review found a bottom dock could obscure viewer controls; narrow comparison stacks without horizontal overflow.
- `ui/frontend/index.html` — fixed: theme color matches the approved page background.

Browser verification covered keyboard chapter controls, mouse rotation, keyboard pan/zoom, shared resets and presets, method selection, display point size, input selection, experiment selection and historical runs. No console errors or warnings were observed. The original global focus and reduced-motion rules remain in use.

Known scope limits: only page navigation is stored in the URL; a full refresh returns the story to its first chapter and the latest successful run. Physical projector appearance, forced WebGL context loss and fullscreen API failure were not exercised in this revision.

Audit scope: `ui/frontend/src/**/*`, production FastAPI application, and the rendered local interface. The review used the current Web Interface Guidelines fetched on 2026-11-04 and a real browser session at `http://127.0.0.1:8000`.

## Issues found and fixed

- `ui/frontend/src/App.tsx` — added a keyboard-visible skip link and semantic main target.
- `ui/frontend/src/App.tsx` — changed primary navigation from action buttons to real hash links; the URL now reflects the selected page.
- `ui/frontend/src/App.tsx` — added explicit image dimensions, useful alternate text, native labels, control names, and `autocomplete="off"` for non-auth selects.
- `ui/frontend/src/App.tsx` — removed the clickable non-semantic modal backdrop; retained explicit Cancel and Start actions and focused Cancel when the dialog opens.
- `ui/frontend/src/components/PointCloudViewer.tsx` — added keyboard rotate/zoom controls, a focusable labelled viewer, cleanup of WebGL resources, and a static preview fallback when WebGL initialization or PLY loading fails.
- `ui/frontend/src/styles.css` — added visible focus treatment, reduced-motion handling, tabular numerals, heading wrapping, modal overscroll containment, touch-action behavior, and narrower-window metric wrapping.
- `ui/frontend/src/App.tsx` — added actionable empty states for missing smartphone datasets and missing run artifacts.

## Verified outcomes

- Semantic buttons, links, labels, tables, headings, and status text are present.
- Keyboard focus is visible; the point-cloud viewer supports arrow keys and plus/minus zoom in addition to pointer controls.
- Reduced-motion preference is honored.
- All meaningful images include alternate text and dimensions.
- Errors and empty states identify the missing resource and expected next step.
- Dark native controls use explicit background and foreground colors.
- No remote fonts, CDN assets, cloud APIs, authentication, or hidden automatic reconstruction actions are present.
- Browser console check: no error or warning messages during the validated pages and viewer interactions.

## Deliberate project-specific decisions

- Sentence-case interface headings are retained because the approved scientific-console design plan explicitly uses them; mechanical title casing would weaken the established hierarchy.
- The application uses hash navigation rather than a routing dependency. This keeps pages deep-linkable while preserving the small offline dependency surface.
- Three.js is a lazy-loaded viewer chunk because geometry is central but expensive; the rest of the interface remains available before the viewer bundle loads.
