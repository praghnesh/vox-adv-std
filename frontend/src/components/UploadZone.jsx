import { useRef, useState } from 'react';
import { CheckCircle2, FileUp, Loader2, Tag, UploadCloud, X, AlertCircle } from 'lucide-react';
import { uploadDocument } from '../services/api';
import { formatFileSize } from '../utils/formatters';

const ALLOWED_EXTENSIONS = ['.jpg', '.jpeg', '.png', '.pdf'];
const MAX_SIZE_BYTES = 10 * 1024 * 1024;
const SUGGESTED_TAGS = ['invoice', 'receipt', 'notes', 'report', 'id-card'];

export default function UploadZone({ onUploaded }) {
  const inputRef = useRef(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [tagsInput, setTagsInput] = useState('');
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  function validateFile(file) {
    if (!file) return 'Please choose a file to upload.';
    const lowerName = file.name.toLowerCase();
    const hasAllowedExt = ALLOWED_EXTENSIONS.some((ext) => lowerName.endsWith(ext));
    if (!hasAllowedExt) {
      return 'Unsupported format. Please upload a JPG, JPEG, PNG, or PDF file.';
    }
    if (file.size === 0) {
      return 'Selected file is empty (0 bytes).';
    }
    if (file.size > MAX_SIZE_BYTES) {
      return 'File exceeds the 10 MB upload limit.';
    }
    return '';
  }

  function handleSelectFile(file) {
    setErrorMsg('');
    setSuccessMsg('');
    const validationError = validateFile(file);
    if (validationError) {
      setSelectedFile(null);
      setErrorMsg(validationError);
      return;
    }
    setSelectedFile(file);
  }

  function handleDrop(event) {
    event.preventDefault();
    setIsDragging(false);
    const file = event.dataTransfer?.files?.[0];
    if (file) {
      handleSelectFile(file);
    }
  }

  function addSuggestedTag(tag) {
    const existing = tagsInput
      .split(',')
      .map((t) => t.trim().toLowerCase())
      .filter(Boolean);
    if (!existing.includes(tag)) {
      setTagsInput([...existing, tag].join(', '));
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (!selectedFile) {
      setErrorMsg('Please select a JPG, JPEG, PNG, or PDF file first.');
      return;
    }

    setIsUploading(true);
    setErrorMsg('');
    setSuccessMsg('');

    try {
      const created = await uploadDocument(selectedFile, tagsInput);
      if (created.processing_status === 'failed') {
        setErrorMsg(
          `Uploaded "${created.file_name}", but extraction failed: ${created.error_message || 'Unreadable file.'}`
        );
      } else {
        setSuccessMsg(
          `Uploaded "${created.file_name}" and extracted ${created.word_count} word(s).`
        );
      }
      setSelectedFile(null);
      setTagsInput('');
      if (inputRef.current) {
        inputRef.current.value = '';
      }
      onUploaded?.(created);
    } catch (err) {
      setErrorMsg(err.message || 'Upload failed. Please try again.');
    } finally {
      setIsUploading(false);
    }
  }

  return (
    <section className="card upload-card" aria-label="Upload document">
      <div className="section-heading">
        <div>
          <h2>Upload Document or Image</h2>
          <p>Accepts JPG, JPEG, PNG, and PDF up to 10 MB with automatic OCR text extraction.</p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="upload-form">
        <div
          className={`dropzone ${isDragging ? 'dropzone-active' : ''} ${selectedFile ? 'dropzone-ready' : ''}`}
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          onClick={() => !isUploading && inputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if ((e.key === 'Enter' || e.key === ' ') && !isUploading) {
              e.preventDefault();
              inputRef.current?.click();
            }
          }}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".jpg,.jpeg,.png,.pdf,image/jpeg,image/png,application/pdf"
            className="visually-hidden"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) handleSelectFile(file);
            }}
            disabled={isUploading}
          />

          {selectedFile ? (
            <div className="selected-file-box" onClick={(e) => e.stopPropagation()}>
              <div className="selected-file-info">
                <FileUp size={22} className="accent-icon" />
                <div>
                  <p className="selected-file-name">{selectedFile.name}</p>
                  <p className="selected-file-size">{formatFileSize(selectedFile.size)}</p>
                </div>
              </div>
              <button
                type="button"
                className="icon-btn"
                onClick={() => {
                  setSelectedFile(null);
                  if (inputRef.current) inputRef.current.value = '';
                }}
                disabled={isUploading}
                aria-label="Clear selected file"
              >
                <X size={16} />
              </button>
            </div>
          ) : (
            <div className="dropzone-prompt">
              <UploadCloud size={30} className="accent-icon" />
              <p className="dropzone-title">
                Drag &amp; drop a file here, or <span className="link-text">browse</span>
              </p>
              <p className="dropzone-hint">Supports JPG, JPEG, PNG &amp; PDF (max 10 MB)</p>
            </div>
          )}
        </div>

        <div className="upload-controls">
          <div className="tags-input-group">
            <label htmlFor="doc-tags-input" className="field-label">
              <Tag size={14} />
              <span>Tags / Categories (optional)</span>
            </label>
            <input
              id="doc-tags-input"
              type="text"
              className="text-input"
              placeholder="e.g. invoice, finance, 2026"
              value={tagsInput}
              onChange={(e) => setTagsInput(e.target.value)}
              disabled={isUploading}
            />
            <div className="tag-suggestions">
              {SUGGESTED_TAGS.map((tag) => (
                <button
                  key={tag}
                  type="button"
                  className="tag-suggestion-chip"
                  onClick={() => addSuggestedTag(tag)}
                  disabled={isUploading}
                >
                  + {tag}
                </button>
              ))}
            </div>
          </div>

          <button
            type="submit"
            className="btn btn-primary upload-submit-btn"
            disabled={isUploading || !selectedFile}
          >
            {isUploading ? (
              <>
                <Loader2 size={17} className="spin" />
                <span>Uploading &amp; Extracting...</span>
              </>
            ) : (
              <>
                <UploadCloud size={17} />
                <span>Upload &amp; Run OCR</span>
              </>
            )}
          </button>
        </div>

        {errorMsg && (
          <div className="alert alert-error" role="alert">
            <AlertCircle size={17} />
            <span>{errorMsg}</span>
          </div>
        )}

        {successMsg && (
          <div className="alert alert-success" role="status">
            <CheckCircle2 size={17} />
            <span>{successMsg}</span>
          </div>
        )}
      </form>
    </section>
  );
}
