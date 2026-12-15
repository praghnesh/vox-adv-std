export function formatFileSize(bytes) {
  if (bytes === null || bytes === undefined || Number.isNaN(bytes)) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  const units = ['KB', 'MB', 'GB'];
  let size = bytes / 1024;
  let unitIndex = 0;
  while (size >= 1024 && unitIndex < units.length - 1) {
    size /= 1024;
    unitIndex += 1;
  }
  return `${size.toFixed(size >= 10 ? 1 : 2)} ${units[unitIndex]}`;
}

export function formatDate(isoString) {
  if (!isoString) return '—';
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return '—';
  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date);
}

export function getStatusMeta(status) {
  switch (status) {
    case 'processed':
      return { label: 'Processed', className: 'badge-processed' };
    case 'failed':
      return { label: 'Failed', className: 'badge-failed' };
    case 'processing':
      return { label: 'Processing', className: 'badge-pending' };
    case 'pending':
    default:
      return { label: 'Pending', className: 'badge-pending' };
  }
}

export function isImageType(fileType) {
  return ['jpg', 'jpeg', 'png'].includes((fileType || '').toLowerCase());
}
