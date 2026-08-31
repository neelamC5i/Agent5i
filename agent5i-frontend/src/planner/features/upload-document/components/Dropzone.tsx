"use client";

import { useCallback, useRef, useState, type DragEvent, type ChangeEvent } from 'react';

const ACCEPT = '.pdf,.png,.jpg,.jpeg,.bpmn,.xml,.vsdx,.csv,.xlsx,.json';
const MAX_FILE_BYTES = 50 * 1024 * 1024;

interface DropzoneProps {
  onFiles: (files: File[]) => void;
  disabled?: boolean;
}

export function Dropzone({ onFiles, disabled }: DropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragActive, setDragActive] = useState(false);
  const [rejected, setRejected] = useState<string[]>([]);

  const accept = useCallback(
    (incoming: FileList | File[]) => {
      const list = Array.from(incoming);
      const ok: File[] = [];
      const bad: string[] = [];
      for (const f of list) {
        if (f.size > MAX_FILE_BYTES) {
          bad.push(`${f.name} — over 50MB`);
          continue;
        }
        ok.push(f);
      }
      setRejected(bad);
      if (ok.length) onFiles(ok);
    },
    [onFiles],
  );

  const onDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragActive(false);
    if (disabled) return;
    if (e.dataTransfer?.files?.length) accept(e.dataTransfer.files);
  };

  const onChange = (e: ChangeEvent<HTMLInputElement>) => {
    if (e.target.files?.length) accept(e.target.files);
    if (inputRef.current) inputRef.current.value = '';
  };

  return (
    <div className="space-y-3">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          if (!disabled) setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={onDrop}
        onClick={() => !disabled && inputRef.current?.click()}
        className={[
          'rounded-xl border-2 border-dashed px-6 py-10 text-center transition-colors cursor-pointer',
          dragActive ? 'border-indigo-500 bg-indigo-50' : 'border-gray-300 bg-white hover:bg-gray-50',
          disabled ? 'opacity-50 cursor-not-allowed' : '',
        ].join(' ')}
        role="button"
        aria-disabled={disabled}
      >
        <p className="text-base font-medium text-gray-900">
          Drag artifacts here, or click to browse
        </p>
        <p className="mt-2 text-sm text-gray-600">
          PDF, PNG, JPG, BPMN, .vsdx, CSV, XLSX, JSON · up to 50MB each · multiple files OK
        </p>
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPT}
          multiple
          hidden
          onChange={onChange}
          disabled={disabled}
        />
      </div>
      {rejected.length > 0 && (
        <ul className="text-xs text-red-600 list-disc list-inside">
          {rejected.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
