import { useCallback, useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, X } from 'lucide-react';
import DocumentDetailModal from './components/DocumentDetailModal';
import DocumentList from './components/DocumentList';
import Header from './components/Header';
import SearchFilterBar from './components/SearchFilterBar';
import StatsDashboard from './components/StatsDashboard';
import UploadZone from './components/UploadZone';
import {
  deleteDocument,
  fetchDocumentDetail,
  fetchDocuments,
  fetchHealth,
  fetchStats,
  retryDocumentOcr,
  updateDocumentMetadata,
} from './services/api';

const DEFAULT_FILTERS = {
  search: '',
  fileType: 'all',
  status: 'all',
  tag: 'all',
  sortBy: 'upload_date',
  sortOrder: 'desc',
  page: 1,
  limit: 10,
};

export default function App() {
  const [health, setHealth] = useState(null);
  const [stats, setStats] = useState(null);
  const [statsLoading, setStatsLoading] = useState(true);
  const [chartVersion, setChartVersion] = useState(1);

  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  const [debouncedSearch, setDebouncedSearch] = useState('');

  const [documents, setDocuments] = useState([]);
  const [availableTags, setAvailableTags] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [docsLoading, setDocsLoading] = useState(true);
  const [docsError, setDocsError] = useState('');

  const [selectedDocId, setSelectedDocId] = useState(null);
  const [selectedDoc, setSelectedDoc] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState('');

  const [retryingId, setRetryingId] = useState(null);
  const [deletingId, setDeletingId] = useState(null);
  const [savingTags, setSavingTags] = useState(false);
  const [confirmDeleteDoc, setConfirmDeleteDoc] = useState(null);
  const [toast, setToast] = useState(null);

  const showToast = useCallback((type, message) => {
    setToast({ type, message });
  }, []);

  useEffect(() => {
    if (!toast) return undefined;
    const timer = setTimeout(() => setToast(null), 4000);
    return () => clearTimeout(timer);
  }, [toast]);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(filters.search);
    }, 280);
    return () => clearTimeout(timer);
  }, [filters.search]);

  const loadHealthAndStats = useCallback(async () => {
    setStatsLoading(true);
    try {
      const [healthData, statsData] = await Promise.all([fetchHealth(), fetchStats()]);
      setHealth(healthData);
      setStats(statsData);
    } catch {
      setHealth((prev) => prev || { database_connected: false });
    } finally {
      setStatsLoading(false);
    }
  }, []);

  const loadDocuments = useCallback(async () => {
    setDocsLoading(true);
    setDocsError('');
    try {
      const res = await fetchDocuments({
        search: debouncedSearch,
        file_type: filters.fileType,
        status: filters.status,
        tag: filters.tag,
        sort_by: filters.sortBy,
        sort_order: filters.sortOrder,
        page: filters.page,
        limit: filters.limit,
      });
      setDocuments(res.items || []);
      setTotalCount(res.total || 0);
      setTotalPages(res.total_pages || 1);
      setAvailableTags(res.available_tags || []);
    } catch (err) {
      setDocsError(err.message || 'Unable to fetch documents.');
    } finally {
      setDocsLoading(false);
    }
  }, [
    debouncedSearch,
    filters.fileType,
    filters.status,
    filters.tag,
    filters.sortBy,
    filters.sortOrder,
    filters.page,
    filters.limit,
  ]);

  useEffect(() => {
    loadHealthAndStats();
  }, [loadHealthAndStats]);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  const refreshAll = useCallback(async () => {
    setChartVersion((v) => v + 1);
    await Promise.all([loadHealthAndStats(), loadDocuments()]);
  }, [loadHealthAndStats, loadDocuments]);

  const handleOpenDetail = useCallback(async (documentId) => {
    setSelectedDocId(documentId);
    setSelectedDoc(null);
    setDetailError('');
    setDetailLoading(true);
    try {
      const detail = await fetchDocumentDetail(documentId);
      setSelectedDoc(detail);
    } catch (err) {
      setDetailError(err.message || 'Failed to load document details.');
    } finally {
      setDetailLoading(false);
    }
  }, []);

  const handleCloseDetail = useCallback(() => {
    setSelectedDocId(null);
    setSelectedDoc(null);
    setDetailError('');
  }, []);

  const handleUploaded = useCallback(
    async (createdDoc) => {
      setFilters((prev) => ({ ...prev, page: 1 }));
      setChartVersion((v) => v + 1);
      await Promise.all([loadHealthAndStats(), loadDocuments()]);
      if (createdDoc?.id) {
        setSelectedDocId(createdDoc.id);
        setSelectedDoc(createdDoc);
        setDetailError('');
        setDetailLoading(false);
      }
    },
    [loadHealthAndStats, loadDocuments]
  );

  const handleRetry = useCallback(
    async (documentId) => {
      setRetryingId(documentId);
      try {
        const updated = await retryDocumentOcr(documentId);
        if (selectedDocId === documentId) {
          setSelectedDoc(updated);
        }
        if (updated.processing_status === 'failed') {
          showToast('error', `Retry failed: ${updated.error_message || 'Extraction error'}`);
        } else {
          showToast('success', `Re-extracted "${updated.file_name}" (${updated.word_count} words).`);
        }
        await refreshAll();
      } catch (err) {
        showToast('error', err.message || 'Failed to retry OCR extraction.');
      } finally {
        setRetryingId(null);
      }
    },
    [refreshAll, selectedDocId, showToast]
  );

  const handleSaveTags = useCallback(
    async (documentId, tags) => {
      setSavingTags(true);
      try {
        const updated = await updateDocumentMetadata(documentId, { tags });
        setSelectedDoc(updated);
        showToast('success', 'Document tags updated.');
        await loadDocuments();
      } catch (err) {
        showToast('error', err.message || 'Failed to save tags.');
      } finally {
        setSavingTags(false);
      }
    },
    [loadDocuments, showToast]
  );

  const handleConfirmDelete = useCallback(async () => {
    if (!confirmDeleteDoc) return;
    const target = confirmDeleteDoc;
    setConfirmDeleteDoc(null);
    setDeletingId(target.id);
    try {
      await deleteDocument(target.id);
      if (selectedDocId === target.id) {
        handleCloseDetail();
      }
      showToast('success', `Deleted "${target.file_name}".`);
      await refreshAll();
    } catch (err) {
      showToast('error', err.message || 'Failed to delete document.');
    } finally {
      setDeletingId(null);
    }
  }, [confirmDeleteDoc, handleCloseDetail, refreshAll, selectedDocId, showToast]);

  return (
    <div className="app-shell">
      <Header
        health={health}
        onRefresh={refreshAll}
        isRefreshing={docsLoading || statsLoading}
      />

      <main className="container main-content">
        {toast && (
          <div
            className={`toast-banner ${toast.type === 'error' ? 'alert-error' : 'alert-success'}`}
            role="status"
          >
            {toast.type === 'error' ? <AlertCircle size={17} /> : <CheckCircle2 size={17} />}
            <span>{toast.message}</span>
            <button
              type="button"
              className="icon-btn"
              onClick={() => setToast(null)}
              aria-label="Dismiss notification"
            >
              <X size={15} />
            </button>
          </div>
        )}

        <StatsDashboard stats={stats} loading={statsLoading} chartVersion={chartVersion} />

        <UploadZone onUploaded={handleUploaded} />

        <section className="card library-card" aria-label="Document library">
          <div className="section-heading">
            <div>
              <h2>Document Library</h2>
              <p>Search extracted text, filter by file format or OCR status, and inspect results.</p>
            </div>
          </div>

          <SearchFilterBar
            filters={filters}
            availableTags={availableTags}
            onChange={(patch) => setFilters((prev) => ({ ...prev, ...patch }))}
            onReset={() => setFilters(DEFAULT_FILTERS)}
          />

          <DocumentList
            documents={documents}
            loading={docsLoading}
            error={docsError}
            page={filters.page}
            totalPages={totalPages}
            totalCount={totalCount}
            retryingId={retryingId}
            deletingId={deletingId}
            onSelectDocument={handleOpenDetail}
            onRetry={handleRetry}
            onDelete={(doc) => setConfirmDeleteDoc(doc)}
            onPageChange={(nextPage) => setFilters((prev) => ({ ...prev, page: nextPage }))}
            onReload={loadDocuments}
          />
        </section>
      </main>

      {selectedDocId && (
        <DocumentDetailModal
          document={selectedDoc}
          loading={detailLoading}
          error={detailError}
          searchQuery={debouncedSearch}
          retrying={retryingId === selectedDocId}
          savingTags={savingTags}
          onClose={handleCloseDetail}
          onRetry={handleRetry}
          onSaveTags={handleSaveTags}
          onDelete={(doc) => setConfirmDeleteDoc(doc)}
        />
      )}

      {confirmDeleteDoc && (
        <div
          className="modal-backdrop"
          onClick={() => setConfirmDeleteDoc(null)}
          role="alertdialog"
          aria-modal="true"
          aria-label="Confirm deletion"
        >
          <div className="confirm-dialog" onClick={(e) => e.stopPropagation()}>
            <h3>Delete Document?</h3>
            <p>
              This will permanently remove <strong>{confirmDeleteDoc.file_name}</strong> and its
              extracted text from MongoDB Atlas and disk storage.
            </p>
            <div className="confirm-actions">
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setConfirmDeleteDoc(null)}
              >
                Cancel
              </button>
              <button
                type="button"
                className="btn btn-danger btn-sm"
                onClick={handleConfirmDelete}
              >
                Delete Permanently
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
