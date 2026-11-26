import type { Calibration, Dataset, Experiments, Health, ReconstructionJob, RunDetail, RunSummary, UploadSession } from './types'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init)
  if (!response.ok) {
    let message = `${response.status} ${response.statusText}`
    try {
      const payload = await response.json() as { detail?: string }
      message = payload.detail || message
    } catch {
      // Keep the HTTP status when the response is not JSON.
    }
    throw new Error(message)
  }
  return response.json() as Promise<T>
}

export const api = {
  health: () => request<Health>('/api/health'),
  datasets: () => request<Dataset[]>('/api/datasets'),
  runs: () => request<RunSummary[]>('/api/runs'),
  run: (runId: string) => request<RunDetail>(`/api/runs/${encodeURIComponent(runId)}`),
  experiments: () => request<Experiments>('/api/experiments'),
  calibration: () => request<Calibration>('/api/calibration'),
  createUpload: () => request<UploadSession>('/api/uploads', { method: 'POST' }),
  uploadImage: (uploadId: string, file: File) => request<UploadSession>(`/api/uploads/${encodeURIComponent(uploadId)}/images?filename=${encodeURIComponent(file.name)}`, {
    method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: file,
  }),
  startReconstruction: (dataset: string, preset: string, uploadId?: string) => request<ReconstructionJob>('/api/reconstruction', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ dataset, preset, upload_id: uploadId }),
  }),
  job: (jobId: string) => request<ReconstructionJob>(`/api/reconstruction/${encodeURIComponent(jobId)}`),
}
