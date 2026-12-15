import { useState } from 'react';
import {
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  Clock,
  Files,
  HardDrive,
} from 'lucide-react';
import { getStatsChartUrl } from '../services/api';
import { formatFileSize } from '../utils/formatters';

export default function StatsDashboard({ stats, loading, chartVersion }) {
  const [showMatplotlibChart, setShowMatplotlibChart] = useState(false);

  const total = stats?.total_documents ?? 0;
  const processed = stats?.processed_count ?? 0;
  const failed = stats?.failed_count ?? 0;
  const pending = stats?.pending_count ?? 0;
  const failedOrPending = stats?.failed_or_pending_count ?? failed + pending;
  const totalBytes = stats?.total_storage_bytes ?? 0;
  const totalWords = stats?.total_words_extracted ?? 0;

  const byFileType = stats?.by_file_type || { pdf: 0, png: 0, jpg: 0, jpeg: 0 };
  const maxTypeCount = Math.max(1, ...Object.values(byFileType));

  return (
    <section className="stats-section" aria-label="Document summary statistics">
      <div className="stats-grid">
        <article className="stat-card">
          <div className="stat-icon stat-icon-blue">
            <Files size={20} />
          </div>
          <div>
            <p className="stat-label">Total Documents</p>
            <p className="stat-value">{loading && !stats ? '—' : total}</p>
            <p className="stat-meta">{totalWords.toLocaleString()} words extracted</p>
          </div>
        </article>

        <article className="stat-card">
          <div className="stat-icon stat-icon-green">
            <CheckCircle2 size={20} />
          </div>
          <div>
            <p className="stat-label">Processed</p>
            <p className="stat-value">{loading && !stats ? '—' : processed}</p>
            <p className="stat-meta">
              {total > 0 ? `${Math.round((processed / total) * 100)}% success rate` : 'Ready for OCR'}
            </p>
          </div>
        </article>

        <article className="stat-card">
          <div className={`stat-icon ${failed > 0 ? 'stat-icon-red' : 'stat-icon-amber'}`}>
            {failed > 0 ? <AlertTriangle size={20} /> : <Clock size={20} />}
          </div>
          <div>
            <p className="stat-label">Failed or Pending</p>
            <p className="stat-value">{loading && !stats ? '—' : failedOrPending}</p>
            <p className="stat-meta">
              {failed} failed · {pending} pending
            </p>
          </div>
        </article>

        <article className="stat-card">
          <div className="stat-icon stat-icon-indigo">
            <HardDrive size={20} />
          </div>
          <div>
            <p className="stat-label">Storage Used</p>
            <p className="stat-value">{loading && !stats ? '—' : formatFileSize(totalBytes)}</p>
            <p className="stat-meta">JPG, JPEG, PNG &amp; PDF</p>
          </div>
        </article>
      </div>

      <div className="card analytics-card">
        <div className="analytics-header">
          <div className="analytics-title">
            <BarChart3 size={18} />
            <h2>Format Breakdown &amp; Analytics</h2>
          </div>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => setShowMatplotlibChart((prev) => !prev)}
          >
            {showMatplotlibChart ? 'Show Interactive Bars' : 'View Matplotlib Chart'}
          </button>
        </div>

        {showMatplotlibChart ? (
          <div className="matplotlib-wrapper">
            <img
              src={getStatsChartUrl(chartVersion)}
              alt="Matplotlib chart of document processing statuses and formats"
              className="matplotlib-img"
            />
          </div>
        ) : (
          <div className="bars-grid">
            {Object.entries(byFileType).map(([type, count]) => {
              const pct = total > 0 ? Math.round((count / maxTypeCount) * 100) : 0;
              return (
                <div className="bar-item" key={type}>
                  <div className="bar-label-row">
                    <span className="type-chip">{type.toUpperCase()}</span>
                    <span className="bar-count">{count} file{count === 1 ? '' : 's'}</span>
                  </div>
                  <div className="bar-track" aria-hidden="true">
                    <div className="bar-fill" style={{ width: `${pct}%` }} />
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
