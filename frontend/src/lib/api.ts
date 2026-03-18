const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

async function fetchApi(endpoint: string, options?: RequestInit) {
  const url = `${API_BASE}${endpoint}`;
  const res = await fetch(url, {
    ...options,
    headers: {
      ...options?.headers,
    },
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `API error: ${res.status}`);
  }

  return res.json();
}

export async function uploadFiles(files: File[]) {
  const formData = new FormData();
  files.forEach((file) => formData.append('files', file));
  return fetchApi('/upload', { method: 'POST', body: formData });
}

export async function classifyFiles() {
  return fetchApi('/classify');
}

export async function profileFiles() {
  return fetchApi('/profile');
}

export async function generateMapping() {
  return fetchApi('/map', { method: 'POST' });
}

export async function updateMapping(mapping: any) {
  return fetchApi('/map', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(mapping),
  });
}

export async function generateCode() {
  return fetchApi('/generate-code', { method: 'POST' });
}

export async function executeTransform() {
  return fetchApi('/transform', { method: 'POST' });
}

export async function getResults() {
  return fetchApi('/results');
}

export async function getPipelineState() {
  return fetchApi('/pipeline-state');
}

export async function getAuditLog() {
  return fetchApi('/audit');
}

export async function resolveExceptions(resolutions: any[]) {
  return fetchApi('/resolve', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(resolutions),
  });
}

export async function downloadFile(filename: string) {
  const url = `${API_BASE}/download/${filename}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Download failed: ${res.status}`);
  const blob = await res.blob();
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  URL.revokeObjectURL(a.href);
}

export { API_BASE };
