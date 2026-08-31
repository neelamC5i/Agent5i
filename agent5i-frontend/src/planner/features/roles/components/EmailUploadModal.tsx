"use client";

import { useState } from 'react';
import { motion } from 'framer-motion';
import { X, Upload } from 'lucide-react';
import Papa from 'papaparse';
import * as XLSX from 'xlsx';

import { Button } from '@/planner/shared/components/ui/Button';

interface EmailUploadModalProps {
  roleName: string;
  initialEmails: string[];
  onSave: (emails: string[]) => void;
  onClose: () => void;
}

export function EmailUploadModal({
  roleName,
  initialEmails,
  onSave,
  onClose,
}: EmailUploadModalProps) {
  const [parsedEmails, setParsedEmails] = useState<string[]>(initialEmails);
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);
  const [isParsingFile, setIsParsingFile] = useState(false);
  const [emailValidationErrors, setEmailValidationErrors] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);

  const validateEmail = (email: string): boolean => {
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return emailRegex.test(email);
  };

  const validateAndSetEmails = (emails: string[]): string[] => {
    const trimmedEmails = emails.map((e) => e.trim()).filter(Boolean);
    const uniqueEmails = Array.from(new Set(trimmedEmails));

    const errors: string[] = [];
    const validEmails: string[] = [];

    uniqueEmails.forEach((email) => {
      if (validateEmail(email)) {
        validEmails.push(email);
      } else {
        errors.push(`Invalid email: ${email}`);
      }
    });

    setEmailValidationErrors(errors);
    setParsedEmails(validEmails);
    return validEmails;
  };

  const extractEmailsFromParsedData = (data: any[]): string[] => {
    const emails: string[] = [];

    if (!data || data.length === 0) return emails;

    const firstRow = data[0];

    if (typeof firstRow === 'object' && !Array.isArray(firstRow)) {
      const emailKey = Object.keys(firstRow).find(
        (key) =>
          key.toLowerCase().includes('email') || key.toLowerCase() === 'e-mail'
      );

      if (emailKey) {
        data.forEach((row) => {
          const email = row[emailKey];
          if (email && typeof email === 'string') {
            emails.push(email.trim());
          }
        });
      } else {
        const firstKey = Object.keys(firstRow)[0];
        data.forEach((row) => {
          const email = row[firstKey];
          if (email && typeof email === 'string') {
            emails.push(email.trim());
          }
        });
      }
    } else if (Array.isArray(firstRow)) {
      const potentialHeader = firstRow.find(
        (cell: any) =>
          typeof cell === 'string' && cell.toLowerCase().includes('email')
      );

      if (potentialHeader !== undefined) {
        const emailColumnIndex = firstRow.indexOf(potentialHeader);
        data.slice(1).forEach((row: any[]) => {
          if (row[emailColumnIndex] && typeof row[emailColumnIndex] === 'string') {
            emails.push(row[emailColumnIndex].trim());
          }
        });
      } else {
        const startIndex =
          typeof firstRow[0] === 'string' && firstRow[0].toLowerCase().includes('email')
            ? 1
            : 0;
        data.slice(startIndex).forEach((row: any[]) => {
          if (row[0] && typeof row[0] === 'string') {
            emails.push(row[0].trim());
          }
        });
      }
    }

    return emails;
  };

  const handleFileUpload = async (file: File) => {
    setIsParsingFile(true);
    setUploadedFile(file);
    setEmailValidationErrors([]);
    setError(null);

    try {
      const fileExtension = file.name.split('.').pop()?.toLowerCase();

      if (fileExtension === 'csv') {
        Papa.parse(file, {
          complete: (results) => {
            const emails = extractEmailsFromParsedData(results.data);
            validateAndSetEmails(emails);
            setIsParsingFile(false);
          },
          error: (parseError) => {
            setError(`Error parsing CSV: ${parseError.message}`);
            setIsParsingFile(false);
          },
          header: true,
          skipEmptyLines: true,
        });
      } else if (fileExtension === 'xlsx' || fileExtension === 'xls') {
        const reader = new FileReader();
        reader.onload = (e) => {
          try {
            const data = e.target?.result;
            const workbook = XLSX.read(data, { type: 'binary' });
            const firstSheet = workbook.Sheets[workbook.SheetNames[0]];
            const jsonData = XLSX.utils.sheet_to_json(firstSheet, { header: 1 });
            const emails = extractEmailsFromParsedData(jsonData);
            validateAndSetEmails(emails);
            setIsParsingFile(false);
          } catch (parseError: any) {
            setError(`Error parsing Excel: ${parseError.message}`);
            setIsParsingFile(false);
          }
        };
        reader.onerror = () => {
          setError('Error reading file');
          setIsParsingFile(false);
        };
        reader.readAsBinaryString(file);
      } else {
        setError('Unsupported file format. Please upload CSV or Excel file.');
        setIsParsingFile(false);
      }
    } catch (parseError: any) {
      setError(`Error processing file: ${parseError.message}`);
      setIsParsingFile(false);
    }
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    const file = e.dataTransfer.files?.[0];
    if (file) {
      handleFileUpload(file);
    }
  };

  const handleDragOver = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
  };

  const handleSave = () => {
    onSave(parsedEmails);
  };

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0, scale: 0.95 }}
        className="bg-white rounded-xl shadow-xl w-full max-w-lg"
      >
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-gray-200">
          <div>
            <h2 className="text-lg font-semibold text-gray-950">
              Upload Emails
            </h2>
            <p className="text-sm text-gray-600 mt-0.5">
              Assign users to <span className="font-medium">{roleName}</span>
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1 text-gray-400 hover:text-gray-600 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-4">
          {error && (
            <div className="p-3 bg-error-50 border border-error-200 rounded-md">
              <p className="text-sm text-error-700">{error}</p>
            </div>
          )}

          <div
            onDrop={handleDrop}
            onDragOver={handleDragOver}
            className="border-2 border-dashed border-gray-300 rounded-lg p-6 text-center hover:border-primary-400 transition-colors cursor-pointer"
          >
            <input
              type="file"
              id="email-file-upload"
              accept=".csv,.xlsx,.xls"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) {
                  handleFileUpload(file);
                }
              }}
              className="hidden"
            />
            <label htmlFor="email-file-upload" className="cursor-pointer">
              <div className="flex flex-col items-center">
                <Upload className="w-10 h-10 text-gray-400 mb-3" />
                {uploadedFile ? (
                  <div>
                    <p className="text-sm font-medium text-gray-700">
                      {uploadedFile.name}
                    </p>
                    <p className="text-xs text-gray-500 mt-1">
                      Click to replace file
                    </p>
                  </div>
                ) : (
                  <div>
                    <p className="text-sm font-medium text-gray-700">
                      Click to upload or drag and drop
                    </p>
                    <p className="text-xs text-gray-500 mt-1">
                      CSV or Excel (.xlsx, .xls)
                    </p>
                  </div>
                )}
              </div>
            </label>
          </div>

          {isParsingFile && (
            <div className="flex items-center gap-2 text-sm text-gray-600">
              <svg
                className="animate-spin h-4 w-4 text-primary-500"
                fill="none"
                viewBox="0 0 24 24"
              >
                <circle
                  className="opacity-25"
                  cx="12"
                  cy="12"
                  r="10"
                  stroke="currentColor"
                  strokeWidth="4"
                ></circle>
                <path
                  className="opacity-75"
                  fill="currentColor"
                  d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                ></path>
              </svg>
              Parsing file...
            </div>
          )}

          {parsedEmails.length > 0 && !isParsingFile && (
            <div className="p-4 bg-success-50 border border-success-200 rounded-md">
              <p className="text-sm font-medium text-success-700 mb-2">
                ✓ Found {parsedEmails.length} valid email
                {parsedEmails.length > 1 ? 's' : ''}
              </p>
              <div className="max-h-32 overflow-y-auto">
                <div className="flex flex-wrap gap-2">
                  {parsedEmails.slice(0, 10).map((email, idx) => (
                    <span
                      key={idx}
                      className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-success-100 text-success-800"
                    >
                      {email}
                    </span>
                  ))}
                  {parsedEmails.length > 10 && (
                    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-gray-100 text-gray-600">
                      +{parsedEmails.length - 10} more
                    </span>
                  )}
                </div>
              </div>
            </div>
          )}

          {emailValidationErrors.length > 0 && !isParsingFile && (
            <div className="p-3 bg-warning-50 border border-warning-200 rounded-md">
              <p className="text-sm font-medium text-warning-700 mb-1">
                ⚠ {emailValidationErrors.length} invalid email
                {emailValidationErrors.length > 1 ? 's' : ''} found
              </p>
              <ul className="text-xs text-warning-600 list-disc list-inside max-h-20 overflow-y-auto">
                {emailValidationErrors.slice(0, 5).map((err, idx) => (
                  <li key={idx}>{err}</li>
                ))}
                {emailValidationErrors.length > 5 && (
                  <li>+{emailValidationErrors.length - 5} more errors</li>
                )}
              </ul>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-3 p-6 border-t border-gray-200">
          <Button type="button" variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button
            type="button"
            variant="primary"
            onClick={handleSave}
            disabled={parsedEmails.length === 0}
          >
            Save Emails
          </Button>
        </div>
      </motion.div>
    </div>
  );
}
