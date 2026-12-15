import { ArrowUpDown, Filter, Search, X } from 'lucide-react';

export default function SearchFilterBar({
  filters,
  availableTags,
  onChange,
  onReset,
}) {
  const hasActiveFilters =
    Boolean(filters.search) ||
    filters.fileType !== 'all' ||
    filters.status !== 'all' ||
    filters.tag !== 'all' ||
    filters.sortBy !== 'upload_date' ||
    filters.sortOrder !== 'desc';

  return (
    <div className="filter-bar">
      <div className="search-input-wrap">
        <Search size={16} className="search-icon" />
        <input
          type="search"
          className="text-input search-input"
          placeholder="Search by file name, extracted text, or tag..."
          value={filters.search}
          onChange={(e) => onChange({ search: e.target.value, page: 1 })}
          aria-label="Search documents"
        />
      </div>

      <div className="filter-controls">
        <label className="select-wrap" aria-label="Filter by file type">
          <Filter size={14} />
          <select
            value={filters.fileType}
            onChange={(e) => onChange({ fileType: e.target.value, page: 1 })}
          >
            <option value="all">All Types</option>
            <option value="pdf">PDF</option>
            <option value="png">PNG</option>
            <option value="jpg">JPG</option>
            <option value="jpeg">JPEG</option>
            <option value="images">All Images</option>
          </select>
        </label>

        <label className="select-wrap" aria-label="Filter by processing status">
          <select
            value={filters.status}
            onChange={(e) => onChange({ status: e.target.value, page: 1 })}
          >
            <option value="all">All Statuses</option>
            <option value="processed">Processed</option>
            <option value="pending">Pending</option>
            <option value="failed">Failed</option>
            <option value="pending_or_failed">Pending or Failed</option>
          </select>
        </label>

        <label className="select-wrap" aria-label="Filter by tag">
          <select
            value={filters.tag}
            onChange={(e) => onChange({ tag: e.target.value, page: 1 })}
          >
            <option value="all">All Tags</option>
            {availableTags.map((tag) => (
              <option key={tag} value={tag}>
                #{tag}
              </option>
            ))}
          </select>
        </label>

        <label className="select-wrap" aria-label="Sort documents">
          <ArrowUpDown size={14} />
          <select
            value={`${filters.sortBy}:${filters.sortOrder}`}
            onChange={(e) => {
              const [sortBy, sortOrder] = e.target.value.split(':');
              onChange({ sortBy, sortOrder, page: 1 });
            }}
          >
            <option value="upload_date:desc">Newest First</option>
            <option value="upload_date:asc">Oldest First</option>
            <option value="file_name:asc">Name (A–Z)</option>
            <option value="file_name:desc">Name (Z–A)</option>
            <option value="file_size:desc">Largest First</option>
            <option value="processing_status:asc">Status</option>
          </select>
        </label>

        {hasActiveFilters && (
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={onReset}
          >
            <X size={14} />
            <span>Reset</span>
          </button>
        )}
      </div>
    </div>
  );
}
