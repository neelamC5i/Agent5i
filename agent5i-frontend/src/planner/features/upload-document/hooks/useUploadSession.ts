"use client";

import { useCallback, useEffect, useRef, useState } from 'react';

import {
  createUploadSession,
  deleteUploadedFile,
  getUploadSession,
  uploadFiles,
} from '../api';
import type { UploadSessionRead } from '../types';

const POLL_INTERVAL_MS = 2000;

interface UseUploadSessionResult {
  session: UploadSessionRead | null;
  loading: boolean;
  error: string | null;
  uploadingCount: number;
  hasParsed: boolean;
  inFlight: boolean;
  ensureSession: () => Promise<UploadSessionRead>;
  addFiles: (files: File[]) => Promise<void>;
  removeDoc: (docId: string) => Promise<void>;
  reset: () => void;
}

/**
 * Lazy session lifecycle. The session is only created the first time the user
 * actually drops a file — a user who lands on the page and leaves doesn't
 * leave an empty session row behind.
 */
export function useUploadSession(domain?: string | null): UseUploadSessionResult {
  const [session, setSession] = useState<UploadSessionRead | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [uploadingCount, setUploadingCount] = useState(0);

  const sessionRef = useRef<UploadSessionRead | null>(null);
  const pollHandle = useRef<number | null>(null);

  useEffect(() => {
    sessionRef.current = session;
  }, [session]);

  const stopPolling = useCallback(() => {
    if (pollHandle.current !== null) {
      window.clearInterval(pollHandle.current);
      pollHandle.current = null;
    }
  }, []);

  const startPolling = useCallback(() => {
    if (pollHandle.current !== null) return;
    pollHandle.current = window.setInterval(async () => {
      const current = sessionRef.current;
      // No valid session id to poll — bail out rather than hammering
      // `/sessions/undefined/` forever.
      if (!current?.id) {
        stopPolling();
        return;
      }
      try {
        const fresh = await getUploadSession(current.id);
        setSession(fresh);
        const stillBusy = fresh.documents.some(
          (d) => d.status === 'queued' || d.status === 'parsing',
        );
        if (!stillBusy) stopPolling();
      } catch (err) {
        // Transient — keep polling. Surface only fatal errors.
        console.error('[upload] poll failed', err);
      }
    }, POLL_INTERVAL_MS);
  }, [stopPolling]);

  useEffect(() => () => stopPolling(), [stopPolling]);

  const ensureSession = useCallback(async (): Promise<UploadSessionRead> => {
    if (sessionRef.current) return sessionRef.current;
    setLoading(true);
    try {
      const created = await createUploadSession(domain);
      setSession(created);
      sessionRef.current = created;
      return created;
    } finally {
      setLoading(false);
    }
  }, [domain]);

  const addFiles = useCallback(
    async (files: File[]) => {
      if (!files.length) return;
      setError(null);
      setUploadingCount((c) => c + files.length);
      try {
        const current = await ensureSession();
        // The upload endpoint returns the new documents, not the session, so
        // re-fetch the session to get authoritative state before polling.
        await uploadFiles(current.id, files, domain);
        const refreshed = await getUploadSession(current.id);
        setSession(refreshed);
        startPolling();
      } catch (err: any) {
        setError(err?.message ?? 'Upload failed');
      } finally {
        setUploadingCount((c) => Math.max(0, c - files.length));
      }
    },
    [ensureSession, startPolling, domain],
  );

  const removeDoc = useCallback(
    async (docId: string) => {
      const current = sessionRef.current;
      if (!current) return;
      setError(null);
      try {
        await deleteUploadedFile(current.id, docId);
        const updated = await getUploadSession(current.id);
        setSession(updated);
        const stillBusy = updated.documents.some(
          (d) => d.status === 'queued' || d.status === 'parsing',
        );
        if (!stillBusy) stopPolling();
      } catch (err: any) {
        setError(err?.message ?? 'Failed to remove file');
      }
    },
    [stopPolling],
  );

  const reset = useCallback(() => {
    stopPolling();
    setSession(null);
    sessionRef.current = null;
    setError(null);
    setUploadingCount(0);
  }, [stopPolling]);

  const docs = session?.documents ?? [];
  const inFlight = docs.some((d) => d.status === 'queued' || d.status === 'parsing');
  const hasParsed = docs.some((d) => d.status === 'parsed');

  return {
    session,
    loading,
    error,
    uploadingCount,
    hasParsed,
    inFlight,
    ensureSession,
    addFiles,
    removeDoc,
    reset,
  };
}
