// Thin wrapper around the backend HTTP API. No image processing happens here.

// Throws an Error with the backend's "detail" message, so the UI can show it.
async function request(url, options = {}) {
  let response
  try {
    response = await fetch(url, options)
  } catch {
    throw new Error('Cannot reach the backend. Is it running?')
  }
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`
    try {
      const body = await response.json()
      if (typeof body.detail === 'string') detail = body.detail
      else if (body.detail) detail = JSON.stringify(body.detail)
    } catch {
      // Body was not JSON; keep the status text.
    }
    throw new Error(detail)
  }
  return response
}

async function postJson(url, body) {
  const response = await request(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  return response.json()
}

export async function listSamples() {
  return (await request('/api/samples')).json()
}

export function loadImageFromPath(path) {
  return postJson('/api/image/load', { path })
}

export async function uploadImage(file) {
  const form = new FormData()
  form.append('file', file)
  return (await request('/api/image/upload', { method: 'POST', body: form })).json()
}

// Image URLs get a changing "v" parameter so the browser fetches the new image.
export function inputImageUrl(version) {
  return `/api/workspace/input?v=${version}`
}

export function resultImageUrl(version) {
  return `/api/workspace/result?v=${version}`
}

export function applyPipeline(params) {
  return postJson('/api/pipeline/apply', params)
}

// Base image scaled with one interpolation method, as a Blob (errors keep their message).
export async function fetchInterpolation(method, width, height) {
  const query = `width=${width}&height=${height}`
  return (await request(`/api/geometry/interpolation/${method}?${query}`)).blob()
}

export function saveConfig(path) {
  return postJson('/api/config/save', { path })
}

export function loadConfig(path) {
  return postJson('/api/config/load', { path })
}

export async function getPipelineParams() {
  return (await request('/api/pipeline/params')).json()
}

export function resetResult() {
  return postJson('/api/workspace/reset', {})
}

export function saveResult(path) {
  return postJson('/api/workspace/save', { path })
}

export function resultDownloadUrl(format) {
  return `/api/workspace/result/download?format=${format}`
}

export function openVideo(path) {
  return postJson('/api/video/open', { path })
}

// Returns the frame as a Blob (fetched, not set as <img src>, so errors have a message).
export async function fetchVideoFrame(index) {
  return (await request(`/api/video/frame?index=${index}`)).blob()
}

export function captureVideoFrame(index) {
  return postJson('/api/video/capture', { index })
}

export function openCamera(index) {
  return postJson('/api/camera/open', { index })
}

export async function fetchCameraFrame() {
  return (await request('/api/camera/frame')).blob()
}

export function captureCameraFrame() {
  return postJson('/api/camera/capture', {})
}

export function closeCamera() {
  return postJson('/api/camera/close', {})
}

// Marker tracking: the backend finds the marker and sends its position to the game.
export async function getTrackingParams() {
  return (await request('/api/tracking/params')).json()
}

export async function setTrackingParams(params) {
  const response = await request('/api/tracking/params', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params),
  })
  return response.json()
}

// x, y: clicked point in pixels of the frame; returns the parameters with the new HSV range.
export function pickTrackingColor(x, y) {
  return postJson('/api/tracking/pick', { x, y })
}

export function startTracking(port) {
  return postJson('/api/tracking/start', { port })
}

export function stopTracking() {
  return postJson('/api/tracking/stop', {})
}

export async function getTrackingStatus() {
  return (await request('/api/tracking/status')).json()
}

// view: 'overlay' (grid, cell, marker center) or 'mask' (pixels of the marker color).
export async function fetchTrackingFrame(view) {
  return (await request(`/api/tracking/frame?view=${view}`)).blob()
}

export function saveTrackingConfig(path) {
  return postJson('/api/tracking/config/save', { path })
}

export function loadTrackingConfig(path) {
  return postJson('/api/tracking/config/load', { path })
}

export function storeComparisonSlot(slot) {
  return postJson(`/api/compare/${slot}`, {})
}

export async function getComparison() {
  return (await request('/api/compare')).json()
}

export function comparisonImageUrl(slot, version) {
  return `/api/compare/${slot}/image?v=${version}`
}

export async function getChannels(source) {
  return (await request(`/api/channels/${source}`)).json()
}

export function channelImageUrl(source, channel, version) {
  return `/api/channels/${source}/${channel}?v=${version}`
}

export async function getHistograms() {
  return (await request('/api/histograms')).json()
}

// Segmentation of the current result (P05).
export function applySegmentation(params) {
  return postJson('/api/segmentation/apply', params)
}

export async function getSegmentationParams() {
  return (await request('/api/segmentation/params')).json()
}

// kind: 'mask' (binary 0/255) or 'masked' (the result with the mask applied).
export function segmentationImageUrl(kind, version) {
  return `/api/segmentation/${kind}?v=${version}`
}

export function saveMask(path) {
  return postJson('/api/segmentation/mask/save', { path })
}

export function maskDownloadUrl() {
  return '/api/segmentation/mask/download'
}

export function saveSegmentationConfig(path) {
  return postJson('/api/segmentation/config/save', { path })
}

export function loadSegmentationConfig(path) {
  return postJson('/api/segmentation/config/load', { path })
}

// Difference B - A of the stored inputs (marks hidden by +-1 changes).
export async function getDifferenceDefaults() {
  return (await request('/api/compare/difference/defaults')).json()
}

export function computeDifference(params) {
  return postJson('/api/compare/difference', params)
}

// view: 'raw' | 'filtered' | 'mask' | 'overlay'
export function differenceImageUrl(view, version) {
  return `/api/compare/difference/${view}?v=${version}`
}

export function saveDifferenceMask(path) {
  return postJson('/api/compare/difference/mask/save', { path })
}

// Reference (A) and sample (B) loaded straight from a file.
export function loadSlot(slot, path) {
  return postJson(`/api/compare/${slot}/load`, { path })
}

export async function uploadSlot(slot, file) {
  const form = new FormData()
  form.append('file', file)
  return (await request(`/api/compare/${slot}/upload`, { method: 'POST', body: form })).json()
}

export function slotGrayUrl(slot, version) {
  return `/api/compare/${slot}/gray?v=${version}`
}

export async function getGrayHistograms() {
  return (await request('/api/compare/histograms')).json()
}

// Gray values of A, B and B - A in a (2 * radius + 1) square around (x, y).
export async function probePoint(x, y, radius) {
  return (await request(`/api/compare/probe?x=${x}&y=${y}&radius=${radius}`)).json()
}
