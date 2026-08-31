"use client";

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { ArrowLeft } from 'lucide-react';

import { apiFetch } from '@/planner/api/apiClient';
import { ENDPOINTS } from '@/planner/api/endpoints';
import { useUserScope } from '@/planner/shared/hooks/useUserScope';
import { useDomainResolution } from '@/planner/shared/hooks/useDomainResolution';
import { useChatStore } from '@/planner/features/chat/store/chatStore';
import type {
  ChatMessage,
  ChatProcessData,
  ConversationState,
  Domain,
} from '@/planner/shared/types/chat';

import { synthesizeUploadSession } from '../api';
import { Dropzone } from '../components/Dropzone';
import { FileRow } from '../components/FileRow';
import { useUploadSession } from '../hooks/useUploadSession';

interface ConversationDetail {
  id: string;
  title: string | null;
  domain: string | null;
  messages: Array<{ role: string; content: string }>;
  current_blueprint: Record<string, any> | null;
  conversation_state: Record<string, any> | null;
}

export default function UploadDocumentPage() {
  const router = useRouter();
  const { isLoading: loadingScope } = useUserScope();
  const { resolved: domain } = useDomainResolution();

  const {
    session,
    error,
    uploadingCount,
    hasParsed,
    inFlight,
    addFiles,
    removeDoc,
  } = useUploadSession(domain);

  const [synthesizing, setSynthesizing] = useState(false);
  const [synthesizeError, setSynthesizeError] = useState<string | null>(null);
  const [removingDocId, setRemovingDocId] = useState<string | null>(null);

  const docs = session?.documents ?? [];
  const failedCount = docs.filter((d) => d.status === 'failed').length;
  const parsedCount = docs.filter((d) => d.status === 'parsed').length;

  const handleSynthesize = async () => {
    if (!session) return;
    setSynthesizing(true);
    setSynthesizeError(null);
    try {
      const result = await synthesizeUploadSession(session.id);

      // Fetch the freshly-created conversation and populate the chat store
      // before navigating (Next.js doesn't support navigation state).
      const detail = await apiFetch<ConversationDetail>(
        ENDPOINTS.CONVERSATION(result.conversation_id),
      );

      const resumeMessages: ChatMessage[] = (detail.messages || []).map((m) => ({
        role: m.role as 'user' | 'assistant',
        content: m.content,
      }));

      const store = useChatStore.getState();
      store.setConversationId(detail.id);
      store.setConversationTitle(detail.title || null);
      store.setMessages(resumeMessages);
      if (detail.current_blueprint) {
        store.setCurrentProcess(detail.current_blueprint as ChatProcessData);
      }
      if (detail.conversation_state) {
        store.setConversationState(detail.conversation_state as ConversationState);
      }
      if (detail.domain) {
        store.setSelectedDomain(detail.domain as Domain);
      }

      router.push('/planner/chat');
    } catch (err: any) {
      setSynthesizeError(err?.message ?? 'Synthesis failed');
    } finally {
      setSynthesizing(false);
    }
  };

  const handleRemove = async (docId: string) => {
    setRemovingDocId(docId);
    try {
      await removeDoc(docId);
    } finally {
      setRemovingDocId(null);
    }
  };

  if (loadingScope) {
    return (
      <div className="h-[calc(100vh-56px)] flex items-center justify-center bg-gray-50">
        <p className="text-sm text-gray-500">Loading…</p>
      </div>
    );
  }

  const canSynthesize = !!session && hasParsed && !inFlight && !synthesizing;

  return (
    <div className="min-h-[calc(100vh-56px)] bg-gray-50">
      <div className="bg-white border-b border-gray-200 px-5 py-3 shrink-0">
        <button
          type="button"
          onClick={() => router.push('/planner/dashboard')}
          className="p-1.5 hover:bg-gray-100 rounded-lg transition-colors text-gray-500 hover:text-gray-700"
          aria-label="Go back"
        >
          <ArrowLeft size={18} />
        </button>
      </div>

      <div className="mx-auto max-w-3xl px-4 py-10">
        <div className="mb-8">
          <h1 className="text-2xl font-semibold text-gray-950">Upload existing process documents</h1>
          <p className="mt-2 text-sm text-gray-600">
            Drop in PDFs, diagrams, BPMN files, Visio (.vsdx), or Celonis exports.
            We&apos;ll extract the AS-IS process and hand off to Alex to clarify the gaps.
          </p>
        </div>

        <Dropzone onFiles={addFiles} disabled={synthesizing} />

        {uploadingCount > 0 && (
          <p className="mt-3 text-xs text-gray-500">
            Uploading {uploadingCount} file{uploadingCount === 1 ? '' : 's'}…
          </p>
        )}
        {error && (
          <p className="mt-3 text-sm text-red-600">{error}</p>
        )}

        {docs.length > 0 && (
          <ul className="mt-6 space-y-2">
            {docs.map((doc) => (
              <FileRow
                key={doc.id}
                doc={doc}
                onRemove={handleRemove}
                removing={removingDocId === doc.id}
              />
            ))}
          </ul>
        )}

        {docs.length > 0 && (
          <div className="mt-8 flex flex-col gap-3 rounded-lg border border-gray-200 bg-white px-5 py-4">
            <div className="flex items-center justify-between text-sm">
              <span className="text-gray-700">
                {parsedCount} parsed
                {failedCount > 0 && (
                  <span className="ml-2 text-red-600">· {failedCount} failed</span>
                )}
                {inFlight && <span className="ml-2 text-blue-600">· still parsing…</span>}
              </span>
              {parsedCount === 0 && !inFlight && (
                <span className="text-xs text-gray-500">
                  Add at least one supported file to continue.
                </span>
              )}
            </div>
            <div className="flex items-center justify-end gap-3">
              <button
                type="button"
                onClick={() => router.push('/planner/dashboard')}
                className="px-4 py-2 rounded-lg border border-gray-300 bg-white text-sm font-medium text-gray-700 hover:bg-gray-50"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleSynthesize}
                disabled={!canSynthesize}
                className="px-5 py-2 rounded-lg bg-indigo-600 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {synthesizing ? 'Building blueprint…' : 'Build blueprint & continue with Alex'}
              </button>
            </div>
            {synthesizeError && (
              <p className="text-xs text-red-600">{synthesizeError}</p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
