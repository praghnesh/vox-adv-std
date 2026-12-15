const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

function buildUrl(path, params) {
  const fullPath = `${API_BASE}${path}`;
  if (!params) return fullPath;
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '' && value !== 'all') {
      query.append(key, String(value));
    }
  });
  const qs = query.toString();
  return qs ? `${fullPath}?${qs}` : fullPath;
}

async function handleResponse(response) {
  const contentType = response.headers.get('content-type') || '';
  const isJson = contentType.includes('application/json');
  const data = isJson ? await response.json() : null;

  if (!response.ok) {
    const message =
      (data && (data.detail || data.message)) ||
      `Request failed with status ${response.status}`;
    throw new Error(typeof message === 'string' ? message : JSON.stringify(message));
  }
  return data;
}

export async function fetchHealth() {
  const res = await fetch(buildUrl('/api/health'));
  return handleResponse(res);
}

export async function fetchDocuments(params) {
  const res = await fetch(buildUrl('/api/documents', params));
  return handleResponse(res);
}

export async function fetchStats() {
  const res = await fetch(buildUrl('/api/documents/stats'));
  return handleResponse(res);
}

export function getStatsChartUrl(cacheBust) {
  return buildUrl('/api/documents/stats/chart', { t: cacheBust });
}

export async function fetchDocumentDetail(documentId) {
  const res = await fetch(buildUrl(`/api/documents/${documentId}`));
  return handleResponse(res);
}

export function getDocumentFileUrl(relativeOrPath) {
  if (!relativeOrPath) return '';
  if (relativeOrPath.startsWith('http://') || relativeOrPath.startsWith('https://')) {
    return relativeOrPath;
  }
  return `${API_BASE}${relativeOrPath}`;
}

export function getDocumentPreviewUrl(documentId, page = 1) {
  return buildUrl(`/api/documents/${documentId}/preview`, { page });
}

export async function uploadDocument(file, tagsText = '') {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('tags', tagsText);

  const res = await fetch(buildUrl('/api/documents/upload'), {
    method: 'POST',
    body: formData,
  });
  return handleResponse(res);
}

export async function retryDocumentOcr(documentId) {
  const res = await fetch(buildUrl(`/api/documents/${documentId}/retry`), {
    method: 'POST',
  });
  return handleResponse(res);
}

export async function updateDocumentMetadata(documentId, payload) {
  const res = await fetch(buildUrl(`/api/documents/${documentId}`), {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return handleResponse(res);
}

export async function deleteDocument(documentId) {
  const res = await fetch(buildUrl(`/api/documents/${documentId}`), {
    method: 'DELETE',
  });
  return handleResponse(res);
}
