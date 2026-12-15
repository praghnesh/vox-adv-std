import { Database, FileScan, RefreshCw } from 'lucide-react';

export default function Header({ health, onRefresh, isRefreshing }) {
  const dbConnected = health?.database_connected;

  return (
    <header className="top-header">
      <div className="container header-inner">
        <div className="brand">
          <div className="brand-icon" aria-hidden="true">
            <FileScan size={22} />
          </div>
          <div>
            <h1>SmartDoc Portal</h1>
            <p className="brand-subtitle">
              Document Management, OCR Extraction &amp; Text Search
            </p>
          </div>
        </div>

        <div className="header-actions">
          <div
            className={`status-pill ${dbConnected ? 'pill-online' : 'pill-offline'}`}
            title={
              dbConnected
                ? `Connected to MongoDB Atlas (${health?.database_name})`
                : 'Database connection unavailable'
            }
          >
            <Database size={14} />
            <span>{dbConnected ? 'MongoDB Atlas Connected' : 'DB Checking...'}</span>
          </div>

          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={onRefresh}
            disabled={isRefreshing}
            aria-label="Refresh documents and metrics"
          >
            <RefreshCw size={15} className={isRefreshing ? 'spin' : ''} />
            <span>Refresh</span>
          </button>
        </div>
      </div>
    </header>
  );
}
