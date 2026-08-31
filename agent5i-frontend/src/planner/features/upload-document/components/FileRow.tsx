import type { UploadedDocumentRead, UploadDocStatus } from '../types';

interface FileRowProps {
  doc: UploadedDocumentRead;
  onRemove?: (docId: string) => void;
  removing?: boolean;
}

const STATUS_STYLES: Record<UploadDocStatus, string> = {
  queued: 'bg-gray-100 text-gray-700',
  parsing: 'bg-blue-100 text-blue-700',
  parsed: 'bg-emerald-100 text-emerald-700',
  failed: 'bg-red-100 text-red-700',
};

const STATUS_LABEL: Record<UploadDocStatus, string> = {
  queued: 'Queued',
  parsing: 'Parsing…',
  parsed: 'Parsed',
  failed: 'Failed',
};

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function FileRow({ doc, onRemove, removing }: FileRowProps) {
  const canRemove = onRemove && doc.status !== 'parsing';

  return (
    <li className="flex items-start gap-4 rounded-lg border border-gray-200 bg-white px-4 py-3">
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <p className="text-sm font-medium text-gray-900 truncate">{doc.filename}</p>
          <span
            className={`text-[11px] uppercase tracking-wide px-2 py-0.5 rounded-full font-semibold ${STATUS_STYLES[doc.status]}`}
          >
            {STATUS_LABEL[doc.status]}
          </span>
        </div>
        <p className="mt-1 text-xs text-gray-500">
          {doc.doc_type} · {formatSize(doc.size_bytes)}
        </p>
        {doc.status === 'parsed' && doc.summary && (
          <p className="mt-1 text-xs text-emerald-700">{doc.summary}</p>
        )}
        {doc.status === 'failed' && doc.parse_error && (
          <p className="mt-1 text-xs text-red-600 line-clamp-2">{doc.parse_error}</p>
        )}
      </div>
      {canRemove && (
        <button
          type="button"
          onClick={() => onRemove!(doc.id)}
          disabled={removing}
          className="text-xs text-gray-500 hover:text-red-600 disabled:opacity-50"
        >
          Remove
        </button>
      )}
    </li>
  );
}
