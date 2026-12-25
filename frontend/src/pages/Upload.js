import React, { useState } from 'react';
import { documentService } from '../services/api';
import { useNavigate } from 'react-router-dom';
import { Upload as UploadIcon, FileText, FileType, Presentation, File } from 'lucide-react';
import { toast } from 'sonner';

const Upload = () => {
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const navigate = useNavigate();

  const handleFileChange = (e) => {
    const selectedFile = e.target.files[0];
    if (selectedFile) {
      const validTypes = [
        'application/pdf',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'application/vnd.openxmlformats-officedocument.presentationml.presentation',
        'text/plain',
      ];
      if (validTypes.includes(selectedFile.type)) {
        setFile(selectedFile);
      } else {
        toast.error('Please upload PDF, DOCX, PPTX, or TXT files only');
      }
    }
  };

  const handleUpload = async () => {
    if (!file) {
      toast.error('Please select a file');
      return;
    }

    setUploading(true);
    const formData = new FormData();
    formData.append('file', file);

    try {
      const { data } = await documentService.upload(formData);
      toast.success('File uploaded successfully!');
      navigate(`/documents/${data.id}`);
    } catch (e) {
      toast.error('Failed to upload file');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="min-h-screen noise-overlay" style={{ background: 'var(--bg-main)' }}>
      <div className="max-w-3xl mx-auto px-4 py-12">
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 bg-[var(--accent-soft)] rounded-2xl border border-[color:var(--border-main)] neo-shadow mb-4">
            <UploadIcon className="w-8 h-8 text-[color:var(--text-main)]" strokeWidth={2.5} />
          </div>
          <h1 className="text-5xl font-bold text-[color:var(--text-main)] tracking-tight mb-2" style={{ fontFamily: 'Outfit, sans-serif' }}>
            Upload Study Material
          </h1>
          <p className="text-lg text-[color:var(--text-main)]" style={{ fontFamily: 'DM Sans, sans-serif' }}>
            Upload PDFs, Word docs, PowerPoints, or text files
          </p>
        </div>

        <div className="card" data-testid="upload-card">
          <div
            className="border border-dashed border-[color:var(--border-main)] rounded-[var(--ui-radius-inner)] p-12 text-center mb-6 bg-[var(--bg-subtle)] transition-all hover:bg-[var(--bg-surface)]"
            onDrop={(e) => {
              e.preventDefault();
              const droppedFile = e.dataTransfer.files[0];
              if (droppedFile) {
                setFile(droppedFile);
              }
            }}
            onDragOver={(e) => e.preventDefault()}
          >
            {!file ? (
              <>
                <FileText className="w-16 h-16 text-[color:var(--text-main)] mx-auto mb-4 opacity-30" strokeWidth={2} />
                <p className="text-lg font-semibold text-[color:var(--text-main)] mb-2">Drag and drop your file here</p>
                <p className="text-sm text-[color:var(--text-main)] mb-4">or</p>
                <label className="btn-primary inline-block cursor-pointer" data-testid="select-file-btn">
                  Choose File
                  <input type="file" onChange={handleFileChange} className="hidden" accept=".pdf,.docx,.pptx,.txt" />
                </label>
                <p className="text-xs text-[color:var(--text-main)] mt-4">Supported: PDF, DOCX, PPTX, TXT (Max 50MB)</p>
              </>
            ) : (
              <div className="space-y-4">
                <FileText className="w-16 h-16 text-[color:var(--text-main)] mx-auto" strokeWidth={2.5} />
                <p className="text-lg font-semibold text-[color:var(--text-main)]">{file.name}</p>
                <p className="text-sm text-[color:var(--text-main)]">{(file.size / 1024 / 1024).toFixed(2)} MB</p>
                <button
                  onClick={() => setFile(null)}
                  className="text-sm font-semibold link-accent"
                  data-testid="remove-file-btn"
                >
                  Remove file
                </button>
              </div>
            )}
          </div>

          {file && (
            <button
              onClick={handleUpload}
              disabled={uploading}
              className="btn-primary w-full"
              data-testid="upload-btn"
            >
              {uploading ? 'Uploading...' : 'Upload & Process'}
            </button>
          )}
        </div>

        <div className="mt-8 grid grid-cols-2 md:grid-cols-4 gap-4">
          {[
            { type: 'PDF', Icon: FileText },
            { type: 'DOCX', Icon: FileType },
            { type: 'PPTX', Icon: Presentation },
            { type: 'TXT', Icon: File },
          ].map((format) => (
            <div
              key={format.type}
              className="p-4 bg-[var(--bg-surface)] rounded-[var(--ui-radius-inner)] border border-[color:var(--border-main)] text-center"
            >
              <format.Icon className="w-7 h-7 mx-auto mb-2 text-[color:var(--text-main)]" strokeWidth={1.8} aria-hidden="true" />
              <p className="font-semibold text-[color:var(--text-main)]">{format.type}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export default Upload;
