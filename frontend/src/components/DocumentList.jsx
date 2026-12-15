import {
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Eye,
  FileImage,
  FileText,
  FolderOpen,
  Loader2,
  RotateCcw,
  Trash2,
} from 'lucide-react';
import { formatDate, formatFileSize, getStatusMeta, isImageType } from '../utils/formatters';

export default function DocumentList({
  documents,
  loading,
  error,
  page,
  totalPages,
  totalCount,
  retryingId,
  deletingId,
  onSelectDocument,
  onRetry,
  onDelete,
  onPageChange,
  onReload,
}) {
  if (error) {
    return (
      <div className="state-box state-error" role="alert">
        <AlertCircle size={28} />
        <h3>Could not load documents</h3>
        <p>{error}</p>
        <button type="button" className="btn btn-primary btn-sm" onClick={onReload}>
          Try Again
        </button>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="state-box" aria-busy="true">
        <Loader2 size={28} className="spin accent-icon" />
        <p>Loading documents from MongoDB Atlas...</p>
      </div>
    );
  }

  if (!documents.length) {
    return (
      <div className="state-box">
        <FolderOpen size={34} className="muted-icon" />
        <h3>No documents found</h3>
        <p>Upload a JPG, PNG, or PDF above, or adjust your search and filter criteria.</p>
      </div>
    );
  }

  return (
    <div className="document-list-wrapper">
      {/* Desktop Table */}
      <div className="table-scroll">
        <table className="doc-table">
          <thead>
            <tr>
              <th>Document</th>
              <th>Type</th>
              <th>Uploaded</th>
              <th>Status</th>
              <th>Extracted Snippet</th>
              <th className="actions-col">Actions</th>
            </tr>
          </thead>
          <tbody>
            {documents.map((doc) => {
              const statusMeta = getStatusMeta(doc.processing_status);
              const isBusy = retryingId === doc.id || deletingId === doc.id;
              return (
                <tr key={doc.id} className="doc-row">
                  <td>
                    <button
                      type="button"
                      className="doc-name-btn"
                      onClick={() => onSelectDocument(doc.id)}
                    >
                      {isImageType(doc.file_type) ? (
                        <FileImage size={18} className="accent-icon" />
                      ) : (
                        <FileText size={18} className="pdf-icon" />
                      )}
                      <div>
                        <span className="doc-filename">{doc.file_name}</span>
                        <span className="doc-submeta">
                          {formatFileSize(doc.file_size)}
                          {doc.word_count > 0 ? ` · ${doc.word_count} words` : ''}
                        </span>
                      </div>
                    </button>
                    {doc.tags?.length > 0 && (
                      <div className="inline-tags">
                        {doc.tags.map((tag) => (
                          <span key={tag} className="tag-pill">
                            #{tag}
                          </span>
                        ))}
                      </div>
                    )}
                  </td>
                  <td>
                    <span className="type-chip">{doc.file_type.toUpperCase()}</span>
                  </td>
                  <td className="date-cell">{formatDate(doc.upload_date)}</td>
                  <td>
                    <span className={`status-badge ${statusMeta.className}`}>
                      {statusMeta.label}
                    </span>
                  </td>
                  <td className="snippet-cell">
                    {doc.processing_status === 'failed' ? (
                      <span className="error-snippet">{doc.error_message || 'Extraction failed'}</span>
                    ) : doc.text_preview ? (
                      <span className="text-snippet">{doc.text_preview}</span>
                    ) : (
                      <span className="muted-text">No text extracted</span>
                    )}
                  </td>
                  <td>
                    <div className="row-actions">
                      <button
                        type="button"
                        className="btn btn-secondary btn-xs"
                        onClick={() => onSelectDocument(doc.id)}
                        title="View details & extracted text"
                      >
                        <Eye size={14} />
                        <span>View</span>
                      </button>

                      {doc.processing_status === 'failed' && (
                        <button
                          type="button"
                          className="btn btn-warning btn-xs"
                          onClick={() => onRetry(doc.id)}
                          disabled={isBusy}
                          title="Retry OCR extraction"
                        >
                          <RotateCcw size={14} className={retryingId === doc.id ? 'spin' : ''} />
                          <span>Retry</span>
                        </button>
                      )}

                      <button
                        type="button"
                        className="btn btn-danger-ghost btn-xs"
                        onClick={() => onDelete(doc)}
                        disabled={isBusy}
                        aria-label={`Delete ${doc.file_name}`}
                        title="Delete document"
                      >
                        {deletingId === doc.id ? (
                          <Loader2 size={14} className="spin" />
                        ) : (
                          <Trash2 size={14} />
                        )}
                      </button>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Mobile Cards */}
      <div className="mobile-cards">
        {documents.map((doc) => {
          const statusMeta = getStatusMeta(doc.processing_status);
          const isBusy = retryingId === doc.id || deletingId === doc.id;
          return (
            <article key={doc.id} className="mobile-doc-card">
              <div className="mobile-card-top">
                <button
                  type="button"
                  className="doc-name-btn"
                  onClick={() => onSelectDocument(doc.id)}
                >
                  {isImageType(doc.file_type) ? (
                    <FileImage size={18} className="accent-icon" />
                  ) : (
                    <FileText size={18} className="pdf-icon" />
                  )}
                  <div>
                    <span className="doc-filename">{doc.file_name}</span>
                    <span className="doc-submeta">
                      {doc.file_type.toUpperCase()} · {formatFileSize(doc.file_size)} ·{' '}
                      {formatDate(doc.upload_date)}
                    </span>
                  </div>
                </button>
                <span className={`status-badge ${statusMeta.className}`}>{statusMeta.label}</span>
              </div>

              {doc.tags?.length > 0 && (
                <div className="inline-tags">
                  {doc.tags.map((tag) => (
                    <span key={tag} className="tag-pill">
                      #{tag}
                    </span>
                  ))}
                </div>
              )}

              <p className="mobile-snippet">
                {doc.processing_status === 'failed'
                  ? doc.error_message || 'Extraction failed'
                  : doc.text_preview || 'No text extracted'}
              </p>

              <div className="mobile-card-actions">
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => onSelectDocument(doc.id)}
                >
                  <Eye size={14} />
                  <span>Details</span>
                </button>
                {doc.processing_status === 'failed' && (
                  <button
                    type="button"
                    className="btn btn-warning btn-sm"
                    onClick={() => onRetry(doc.id)}
                    disabled={isBusy}
                  >
                    <RotateCcw size={14} className={retryingId === doc.id ? 'spin' : ''} />
                    <span>Retry</span>
                  </button>
                )}
                <button
                  type="button"
                  className="btn btn-danger-ghost btn-sm"
                  onClick={() => onDelete(doc)}
                  disabled={isBusy}
                >
                  <Trash2 size={14} />
                  <span>Delete</span>
                </button>
              </div>
            </article>
          );
        })}
      </div>

      {/* Pagination */}
      <div className="pagination-bar">
        <span className="pagination-info">
          Showing {documents.length} of {totalCount} document{totalCount === 1 ? '' : 's'} · Page{' '}
          {page} of {totalPages}
        </span>

        <div className="pagination-buttons">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => onPageChange(page - 1)}
            disabled={page <= 1}
          >
            <ChevronLeft size={15} />
            <span>Previous</span>
          </button>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => onPageChange(page + 1)}
            disabled={page >= totalPages}
          >
            <span>Next</span>
            <ChevronRight size={15} />
          </button>
        </div>
      </div>
    </div>
  );
}
