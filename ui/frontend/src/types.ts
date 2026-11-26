export type Page = 'dashboard' | 'reconstruction' | 'viewer' | 'experiments' | 'calibration' | 'demo'

export interface Health {
  status: string
  successful_runs: number
  latest_successful_run: string | null
  frontend_build: boolean
}

export interface Dataset {
  id: string
  name: string
  source: string
  expected_directory: string
  available: boolean
  image_count: number
  sample_resolution: { width: number; height: number } | null
  formats: string[]
  thumbnails: string[]
}

export interface RunSummary {
  run_id: string
  status: string
  dataset: string
  preset: string
  backend: string
  created_at: string
  input_images: number
  registered_images: number
}

export interface FeatureStats {
  method: string
  image_a: string
  image_b: string
  keypoints_a: number
  keypoints_b: number
  raw_matches: number
  filtered_matches: number
  inliers: number
  inlier_ratio: number
  runtime_seconds: number
}

export interface Metrics {
  dataset?: string
  preset?: string
  max_dimension?: number
  status?: string
  input_images?: number
  registered_images?: number
  registration_rate?: number
  sparse_points?: number
  dense_points?: number
  processed_dense_points?: number
  dense_backend?: string
  sparse_runtime_seconds?: number
  dense_runtime_seconds?: number
  total_runtime_seconds?: number
  bounds_min?: number[]
  bounds_max?: number[]
  sift_feature_stats?: FeatureStats
  orb_feature_stats?: FeatureStats
  warnings?: string[]
  error?: string
}

export interface ArtifactLink { name: string; url: string }

export interface CloudArtifact {
  kind: string
  file: string
  exists: boolean
  original_points: number | null
  size_bytes: number | null
  preview_url: string | null
  preview_points?: number | null
}

export interface RunDetail {
  summary: RunSummary
  metrics: Metrics
  artifacts: {
    input_samples: ArtifactLink[]
    features: ArtifactLink[]
    sparse_preview: ArtifactLink | null
    dense_preview: ArtifactLink | null
    point_clouds: Record<'sparse' | 'raw_dense' | 'processed_dense', CloudArtifact>
    logs: ArtifactLink[]
  }
  config: string | null
}

export interface ImageExperiment {
  experiment_id: string
  run_id: string
  input_images: number
  registered_images: number
  registration_rate: number
  sparse_points: number
  raw_dense_points: number
  processed_dense_points: number
  sparse_runtime: number
  dense_runtime: number
  total_runtime: number
  dense_backend: string
  status: string
}

export interface FeatureSummary {
  method: string
  pairs: number
  keypoints: number
  good_matches: number
  inliers: number
  inlier_ratio: number
  runtime_seconds: number
}

export interface Experiments {
  image_count: ImageExperiment[]
  feature_summary: FeatureSummary[]
  feature_records: Array<Record<string, string | number>>
  figures: ArtifactLink[]
}

export interface Calibration {
  status: string
  message?: string
  result_file?: string
  source_type?: string
  tool_status?: string
  real_smartphone_status?: string
  selected_model?: string
  camera_matrix?: number[][]
  distortion_coefficients?: number[]
  reprojection_error?: number
  training_images?: number
  validation_images?: number
  failed_images?: string[]
  image_size?: number[]
}

export interface ReconstructionJob {
  job_id: string
  status: string
  stage?: string
  run_id?: string | null
  logs?: string[]
  return_code?: number | null
  started_at?: string
  completed_at?: string | null
  completed_stages?: number
  total_stages?: number
  error?: string | null
}

export interface UploadSession {
  upload_id: string
  image_count: number
  size_bytes: number
}
