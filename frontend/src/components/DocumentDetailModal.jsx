import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Check,
  ChevronLeft,
  ChevronRight,
  Copy,
  Download,
  ExternalLink,
  FileWarning,
  Loader2,
  RotateCcw,
  Save,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';
import { getDocumentFileUrl, getDocumentPreviewUrl } from '../services/api';
import { formatDate, formatFileSize, getStatusMeta, isImageType } from '../utils/formatters';

function HighlightedText({ text, searchTerm }) {
  if (!text) return null;
  const query = (searchTerm || '').trim();
  if (!query) return <>{text}</>;

  const escaped = query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const regex = new RegExp(`(${escaped})`, 'gi');
  const parts = text.split(regex);

  return (
    <>
      {parts.map((part, idx) =>
        part.toLowerCase() === query.toLowerCase() ? (
          <mark key={idx} className="text-highlight">
            {part}
          </mark>
        ) : (
          <span key={idx}>{part}</span>
        )
      )}
    </>
  );
}

export default function DocumentDetailModal({
  document: doc,
  loading,
  error,
  searchQuery,
  retrying,
  savingTags,
  onClose,
  onRetry,
  onSaveTags,
  onDelete,
}) {
  const [copied, setCopied] = useState(false);
  const [tagsDraft, setTagsDraft] = useState('');
  const [pdfPage, setPdfPage] = useState(1);
  const [previewError, setPreviewError] = useState(false);
  const [isMobileViewport, setIsMobileViewport] = useState(() =>
    typeof window !== 'undefined' ? window.innerWidth <= 768 : false
  );
  const [forceInteractivePdf, setForceInteractivePdf] = useState(false);

  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return undefined;
    const media = window.matchMedia('(max-width: 768px)');
    const update = () => setIsMobileViewport(media.matches);
    update();
    media.addEventListener('change', update);
    return () => media.removeEventListener('change', update);
  }, []);

  useEffect(() => {
    setTagsDraft((doc?.tags || []).join(', '));
    setCopied(false);
    setPdfPage(1);
    setPreviewError(false);
    setForceInteractivePdf(false);
  }, [doc]);

  useEffect(() => {
    function handleKeyDown(e) {
      if (e.key === 'Escape') onClose();
    }
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [onClose]);

  async function handleCopyText() {
    if (!doc?.extracted_text) return;
    try {
      await navigator.clipboard.writeText(doc.extracted_text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  }

  function handleTagsSubmit(e) {
    e.preventDefault();
    if (!doc) return;
    const parsed = tagsDraft
      .split(',')
      .map((t) => t.trim().toLowerCase())
      .filter(Boolean);
    onSaveTags(doc.id, parsed);
  }

  const statusMeta = getStatusMeta(doc?.processing_status);
  const fileUrl = doc ? getDocumentFileUrl(doc.preview_url) : '';
  const downloadUrl = doc ? getDocumentFileUrl(doc.download_url) : '';
  const isImage = isImageType(doc?.file_type);
  const showInteractivePdf = !isImage && !isMobileViewport && forceInteractivePdf;
  const pageCount = Math.max(1, doc?.page_count || 1);
  const renderedPreviewSrc = doc
    ? isImage
      ? fileUrl
      : getDocumentPreviewUrl(doc.id, pdfPage)
    : '';

  return (
    <div
      className="modal-backdrop"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Document details"
    >
      <div className="modal-panel" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="modal-title-group">
            <h2>{doc?.file_name || 'Document Details'}</h2>
            {doc && (
              <div className="modal-badges">
                <span className="type-chip">{doc.file_type.toUpperCase()}</span>
                <span className={`status-badge ${statusMeta.className}`}>{statusMeta.label}</span>
              </div>
            )}
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close details">
            <X size={20} />
          </button>
        </div>

        {loading && (
          <div className="state-box">
            <Loader2 size={28} className="spin accent-icon" />
            <p>Loading document details...</p>
          </div>
        )}

        {!loading && error && (
          <div className="state-box state-error">
            <AlertTriangle size={28} />
            <p>{error}</p>
          </div>
        )}

        {!loading && !error && doc && (
          <div className="detail-grid">
            {/* Preview Column */}
            <div className="detail-preview-col">
              <div className="preview-header">
                <h3>File Preview</h3>
                <div className="preview-links">
                  {!isImage && !isMobileViewport && (
                    <button
                      type="button"
                      className="btn btn-secondary btn-xs"
                      onClick={() => {
                        setPreviewError(false);
                        setForceInteractivePdf((prev) => !prev);
                      }}
                    >
                      <span>{forceInteractivePdf ? 'Page View' : 'Interactive PDF'}</span>
                    </button>
                  )}
                  <a
                    href={fileUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="btn btn-secondary btn-xs"
                  >
                    <ExternalLink size={13} />
                    <span>Open</span>
                  </a>
                  <a href={downloadUrl} className="btn btn-secondary btn-xs">
                    <Download size={13} />
                    <span>Download</span>
                  </a>
                </div>
              </div>

              <div
                className={`preview-frame-box ${
                  showInteractivePdf ? 'preview-frame-box--iframe' : ''
                }`}
              >
                {previewError ? (
                  <div className="preview-fallback">
                    <FileWarning size={28} className="muted-icon" />
                    <p>Preview unavailable for this file.</p>
                    <a href={fileUrl} target="_blank" rel="noreferrer" className="btn btn-secondary btn-xs">
                      Open File Directly
                    </a>
                  </div>
                ) : showInteractivePdf ? (
                  <iframe
                    src={`${fileUrl}#view=FitH`}
                    title={`PDF preview of ${doc.file_name}`}
                    className="preview-pdf"
                  />
                ) : (
                  <img
                    src={renderedPreviewSrc}
                    alt={`Preview of ${doc.file_name}`}
                    className="preview-image"
                    onError={() => setPreviewError(true)}
                  />
                )}
              </div>

              {!isImage && !showInteractivePdf && pageCount > 1 && !previewError && (
                <div className="pdf-page-controls">
                  <button
                    type="button"
                    className="btn btn-secondary btn-xs"
                    disabled={pdfPage <= 1}
                    onClick={() => {
                      setPreviewError(false);
                      setPdfPage((p) => Math.max(1, p - 1));
                    }}
                  >
                    <ChevronLeft size={14} />
                    <span>Prev Page</span>
                  </button>
                  <span className="pagination-info">
                    Page {pdfPage} of {pageCount}
                  </span>
                  <button
                    type="button"
                    className="btn btn-secondary btn-xs"
                    disabled={pdfPage >= pageCount}
                    onClick={() => {
                      setPreviewError(false);
                      setPdfPage((p) => Math.min(pageCount, p + 1));
                    }}
                  >
                    <span>Next Page</span>
                    <ChevronRight size={14} />
                  </button>
                </div>
              )}

              <div className="meta-grid">
                <div className="meta-item">
                  <span className="meta-label">Uploaded</span>
                  <span className="meta-val">{formatDate(doc.upload_date)}</span>
                </div>
                <div className="meta-item">
                  <span className="meta-label">File Size</span>
                  <span className="meta-val">{formatFileSize(doc.file_size)}</span>
                </div>
                <div className="meta-item">
                  <span className="meta-label">Pages</span>
                  <span className="meta-val">{doc.page_count}</span>
                </div>
                <div className="meta-item">
                  <span className="meta-label">OCR Method</span>
                  <span className="meta-val">{doc.ocr_method || '—'}</span>
                </div>
              </div>

              <form onSubmit={handleTagsSubmit} className="detail-tags-form">
                <label htmlFor="detail-tags" className="field-label">
                  Tags (comma-separated)
                </label>
                <div className="detail-tags-row">
                  <input
                    id="detail-tags"
                    type="text"
                    className="text-input"
                    value={tagsDraft}
                    onChange={(e) => setTagsDraft(e.target.value)}
                    placeholder="e.g. invoice, finance"
                  />
                  <button
                    type="submit"
                    className="btn btn-secondary btn-sm"
                    disabled={savingTags}
                  >
                    {savingTags ? <Loader2 size={14} className="spin" /> : <Save size={14} />}
                    <span>Save</span>
                  </button>
                </div>
              </form>
            </div>

            {/* Extracted Text & Actions Column */}
            <div className="detail-text-col">
              {doc.error_message && (
                <div className="alert alert-error" role="alert">
                  <AlertTriangle size={18} />
                  <div className="alert-body">
                    <strong>Extraction Failed</strong>
                    <p>{doc.error_message}</p>
                  </div>
                </div>
              )}

              {doc.ocr_note && (
                <div className="alert alert-info">
                  <span>{doc.ocr_note}</span>
                </div>
              )}

              {(doc.summary_keywords?.length > 0 || doc.summary_text) && (
                <div className="insight-box">
                  <div className="insight-title">
                    <Sparkles size={15} />
                    <span>Keyword Summary</span>
                  </div>
                  {doc.summary_text && <p className="summary-text">{doc.summary_text}</p>}
                  {doc.summary_keywords?.length > 0 && (
                    <div className="keyword-list">
                      {doc.summary_keywords.map((kw) => (
                        <span key={kw} className="keyword-chip">
                          {kw}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              )}

              <div className="extracted-header">
                <div>
                  <h3>Extracted Text</h3>
                  <span className="doc-submeta">
                    {doc.word_count.toLocaleString()} words · {doc.character_count.toLocaleString()}{' '}
                    characters
                  </span>
                </div>

                <div className="extracted-actions">
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={handleCopyText}
                    disabled={!doc.extracted_text}
                  >
                    {copied ? <Check size={14} /> : <Copy size={14} />}
                    <span>{copied ? 'Copied' : 'Copy Text'}</span>
                  </button>
                  <button
                    type="button"
                    className="btn btn-warning btn-sm"
                    onClick={() => onRetry(doc.id)}
                    disabled={retrying}
                  >
                    <RotateCcw size={14} className={retrying ? 'spin' : ''} />
                    <span>{retrying ? 'Retrying...' : 'Retry OCR'}</span>
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger-ghost btn-sm"
                    onClick={() => onDelete(doc)}
                  >
                    <Trash2 size={14} />
                    <span>Delete</span>
                  </button>
                </div>
              </div>

              <div className="extracted-text-box">
                {doc.extracted_text ? (
                  <pre className="extracted-pre">
                    <HighlightedText text={doc.extracted_text} searchTerm={searchQuery} />
                  </pre>
                ) : (
                  <p className="muted-text">
                    {doc.processing_status === 'failed'
                      ? 'No text could be extracted due to an error. Click "Retry OCR" to attempt extraction again.'
                      : 'No readable text was found in this document.'}
                  </p>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
