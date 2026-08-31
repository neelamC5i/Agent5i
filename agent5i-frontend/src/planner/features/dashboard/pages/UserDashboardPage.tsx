"use client";

import { useEffect, useState, useCallback } from 'react';
import { useRouter } from 'next/navigation';
import { motion, AnimatePresence } from 'framer-motion';
import {
  MessageSquare,
  Upload,
  Video,
  Menu,
} from 'lucide-react';
import { useQueryClient, useQuery } from '@tanstack/react-query';

import { HeroSection } from '@/planner/features/dashboard/components/HeroSection';
import { PremiumActionCard } from '@/planner/features/dashboard/components/PremiumActionCard';
import {
  PremiumSidebar,
  type ProjectItem,
} from '@/planner/features/dashboard/components/PremiumSidebar';
import { NoiseTexture } from '@/planner/shared/components/ui/NoiseTexture';
import { GuidedTour } from '@/planner/features/dashboard/components/GuidedTour';
import { apiFetch } from '@/planner/api/apiClient';
import { ENDPOINTS } from '@/planner/api/endpoints';
import { cookieUtils } from '@/lib/cookieUtils';
import { useChatStore } from '@/planner/features/chat/store/chatStore';
import { useUserScope } from '@/planner/shared/hooks/useUserScope';
import type { ChatMessage, ChatProcessData, Domain } from '@/planner/shared/types/chat';

const getAccessToken = () =>
  (typeof window !== 'undefined' && cookieUtils.get('access-token')) || '';

interface ConversationSummary {
  id: string;
  title: string | null;
  domain: string | null;
  is_active: boolean;
  has_blueprint: boolean;
  has_reimagined_blueprint: boolean;
  message_count: number;
  created_at: string | null;
  updated_at: string | null;
  last_message_at: string | null;
  last_edited_at: string | null;
  last_reimagined_at: string | null;
}

interface ConversationDetail {
  id: string;
  title: string | null;
  domain: string | null;
  is_active: boolean;
  messages: Array<{ role: string; content: string }>;
  current_blueprint: Record<string, any> | null;
  reimagined_blueprint: Record<string, any> | null;
  conversation_state: Record<string, any> | null;
  created_at: string | null;
  updated_at: string | null;
  last_message_at: string | null;
  last_edited_at: string | null;
  last_reimagined_at: string | null;
}

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const secondaryPhrases = [
  'Feeling stuck? Browse through our Process Library for inspiration.',
  'Ready to get started? Begin to chat here.',
  'Need help? Our AI assistant is here for you.',
];

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export default function UserDashboard() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const accessToken = getAccessToken();

  const { data: userScope, isLoading: loading } = useUserScope();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [secondaryIndex, setSecondaryIndex] = useState(0);
  const [showTour, setShowTour] = useState(false);

  // -----------------------------------------------------------------------
  // Rotating tagline
  // -----------------------------------------------------------------------
  useEffect(() => {
    const interval = setInterval(() => {
      setSecondaryIndex((prev) => (prev + 1) % secondaryPhrases.length);
    }, 15000);
    return () => clearInterval(interval);
  }, []);

  // -----------------------------------------------------------------------
  // Guided tour check
  // -----------------------------------------------------------------------
  useEffect(() => {
    const hasSeenTour = localStorage.getItem('hasSeenTour');
    if (!hasSeenTour && !loading && userScope) {
      setTimeout(() => setShowTour(true), 1500);
    }
  }, [loading, userScope]);

  // Domain sync to the chat store now lives in useUserScope so every surface
  // reflects the user's group-derived domain, not just this page.

  // -----------------------------------------------------------------------
  // Fetch recent conversations
  // -----------------------------------------------------------------------
  const isDemoMode =
    typeof window !== 'undefined' &&
    localStorage.getItem('demo_mode') === 'true';

  const authTokenForFetch = accessToken || (isDemoMode ? 'demo-token' : null);

  const {
    data: conversations = [],
    isLoading: conversationsLoading,
  } = useQuery<ConversationSummary[]>({
    queryKey: ['conversations'],
    queryFn: () =>
      apiFetch<ConversationSummary[]>(
        ENDPOINTS.CONVERSATIONS,
        {},
        authTokenForFetch,
      ),
    enabled: !!authTokenForFetch,
    staleTime: 30_000,
  });

  const sidebarProjects: ProjectItem[] = conversations.map((c) => ({
    id: c.id,
    title: c.title || 'Untitled',
    conversationId: c.id,
    updatedAt: c.updated_at ?? undefined,
    lastEditedAt: c.last_edited_at ?? c.updated_at ?? undefined,
    hasBlueprint: c.has_blueprint,
    hasReimaginedBlueprint: c.has_reimagined_blueprint,
    messageCount: c.message_count,
    isActive: c.is_active,
  }));

  // -----------------------------------------------------------------------
  // Handlers
  // -----------------------------------------------------------------------

  const handleActionClick = (action: string) => {
    if (action === 'Chat') router.push('/planner/chat');
    else if (action === 'Upload') router.push('/planner/upload');
    else if (action === 'Screen Record') router.push('/planner/screen-record');
  };

  const handleNewProject = () => router.push('/planner/chat');

  const handleLibrary = () => router.push('/planner/library');

  const handleProjectClick = useCallback(
    async (project: ProjectItem) => {
      try {
        const detail = await apiFetch<ConversationDetail>(
          ENDPOINTS.CONVERSATION(project.conversationId),
          {},
          authTokenForFetch,
        );

        const resumeMessages: ChatMessage[] = (detail.messages || []).map(
          (m) => ({ role: m.role as 'user' | 'assistant', content: m.content }),
        );

        const store = useChatStore.getState();

        // Server-side reimagine state (durable; survives client cache busts).
        store.setHasReimaginedBlueprint(detail.reimagined_blueprint !== null);
        store.setReimagineTimestamps({
          lastEditedAt: detail.last_edited_at ?? null,
          lastReimaginedAt: detail.last_reimagined_at ?? null,
        });

        if (detail.reimagined_blueprint && detail.current_blueprint) {
          const bp = detail.current_blueprint as any;
          const sourceId = bp?.blueprint_id || bp?.process_id || 'process_v1';
          store.setReimaginedProcess({
            sourceId,
            data: detail.reimagined_blueprint,
          });

          // Populate the store before navigating to /planner/enhance (it reads from the store)
          store.setConversationId(detail.id);
          store.setConversationTitle(detail.title || null);
          store.setMessages(resumeMessages);
          store.setCurrentProcess(detail.current_blueprint as ChatProcessData);
          if (detail.conversation_state) {
            store.setConversationState(detail.conversation_state as any);
          }
          if (detail.domain) {
            store.setSelectedDomain(detail.domain as Domain);
          }

          router.push('/planner/enhance');
        } else if (detail.current_blueprint) {
          // TODO: Next.js doesn't support passing state via router.push like react-router.
          // Consider using query params, a global store, or sessionStorage to pass resume data.
          store.setConversationId(detail.id);
          store.setConversationTitle(detail.title || null);
          store.setMessages(resumeMessages);
          store.setCurrentProcess(detail.current_blueprint as ChatProcessData);
          if (detail.conversation_state) {
            store.setConversationState(detail.conversation_state as any);
          }
          if (detail.domain) {
            store.setSelectedDomain(detail.domain as Domain);
          }

          router.push('/planner/chat');
        } else {
          store.setConversationId(detail.id);
          store.setConversationTitle(detail.title || null);
          store.setMessages(resumeMessages);
          if (detail.conversation_state) {
            store.setConversationState(detail.conversation_state as any);
          }
          if (detail.domain) {
            store.setSelectedDomain(detail.domain as Domain);
          }

          router.push('/planner/chat');
        }
      } catch (err) {
        console.error('Failed to load conversation detail:', err);
      }
    },
    [authTokenForFetch, router],
  );

  const handleRenameProject = useCallback(
    async (conversationId: string, newTitle: string) => {
      try {
        await apiFetch(
          ENDPOINTS.CONVERSATION(conversationId),
          {
            method: 'PATCH',
            body: JSON.stringify({ title: newTitle }),
          },
          authTokenForFetch,
        );
        queryClient.invalidateQueries({ queryKey: ['conversations'] });
      } catch (err) {
        console.error('Failed to rename conversation:', err);
      }
    },
    [authTokenForFetch, queryClient],
  );

  const handleDeleteProject = useCallback(
    async (conversationId: string) => {
      try {
        await apiFetch(
          ENDPOINTS.CONVERSATION(conversationId),
          { method: 'DELETE' },
          authTokenForFetch,
        );
        queryClient.invalidateQueries({ queryKey: ['conversations'] });
      } catch (err) {
        console.error('Failed to delete conversation:', err);
      }
    },
    [authTokenForFetch, queryClient],
  );

  const handleTourComplete = () => {
    setShowTour(false);
    localStorage.setItem('hasSeenTour', 'true');
  };

  // -----------------------------------------------------------------------
  // Auth gate
  // -----------------------------------------------------------------------
  if (!accessToken && !isDemoMode) {
    return (
      <div
        className="h-[calc(100vh-56px)] flex items-center justify-center"
        style={{ background: '#F5F7FA' }}
      >
        <p className="text-sm text-gray-500">Please sign in to continue.</p>
      </div>
    );
  }

  if (loading) {
    return (
      <div
        className="h-[calc(100vh-56px)] flex items-center justify-center"
        style={{ background: '#F5F7FA' }}
      >
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="flex flex-col items-center gap-4"
        >
          <div
            className="w-12 h-12 rounded-2xl flex items-center justify-center"
            style={{
              background: 'linear-gradient(135deg, #6C00FF 0%, #4A00B3 100%)',
            }}
          >
            <motion.div
              animate={{ rotate: 360 }}
              transition={{ duration: 1, repeat: Infinity, ease: 'linear' }}
              className="w-5 h-5 border-2 border-white border-t-transparent rounded-full"
            />
          </div>
          <p className="text-sm text-gray-500">Loading dashboard…</p>
        </motion.div>
      </div>
    );
  }

  // -----------------------------------------------------------------------
  // Render
  // -----------------------------------------------------------------------
  return (
    <div className="h-[calc(100vh-56px)] flex flex-col" style={{ background: '#F5F7FA' }}>
      <div className="flex flex-1 overflow-hidden">
        {/* Premium Sidebar */}
        <PremiumSidebar
          sidebarOpen={sidebarOpen}
          setSidebarOpen={setSidebarOpen}
          onNewProject={handleNewProject}
          onLibrary={handleLibrary}
          onProjectClick={handleProjectClick}
          onRenameProject={handleRenameProject}
          onDeleteProject={handleDeleteProject}
          searchQuery={searchQuery}
          setSearchQuery={setSearchQuery}
          projects={sidebarProjects}
          isLoading={conversationsLoading}
        />

        {/* Main Content */}
        <main className="flex-1 overflow-y-auto relative">
          {/* Mobile Menu Button */}
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            className="lg:hidden flex items-center justify-between p-4 bg-white border-b border-gray-100"
          >
            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={() => setSidebarOpen(true)}
              className="p-2 rounded-xl hover:bg-gray-100 transition-colors"
            >
              <Menu className="w-6 h-6 text-gray-700" />
            </motion.button>
            <h1
              className="text-lg font-semibold"
              style={{ color: '#0F1720' }}
            >
              Dashboard
            </h1>
            <div className="w-10" />
          </motion.div>

          {/* Premium gradient background */}
          <div
            className="absolute inset-0 overflow-hidden"
            style={{
              background:
                'radial-gradient(ellipse 120% 80% at 50% -20%, rgba(108, 0, 255, 0.08) 0%, rgba(108, 0, 255, 0.03) 40%, transparent 70%), linear-gradient(180deg, #F5F7FA 0%, #FAFAFC 50%, #F5F7FA 100%)',
            }}
          >
            <NoiseTexture />
            <div
              className="absolute top-0 left-1/4 w-96 h-96 rounded-full blur-3xl opacity-30"
              style={{
                background:
                  'radial-gradient(circle, rgba(108, 0, 255, 0.15) 0%, transparent 70%)',
              }}
            />
            <div
              className="absolute top-20 right-1/4 w-64 h-64 rounded-full blur-3xl opacity-20"
              style={{
                background:
                  'radial-gradient(circle, rgba(217, 154, 108, 0.2) 0%, transparent 70%)',
              }}
            />
          </div>

          {/* Content */}
          <div className="relative min-h-full p-8 lg:p-16">
            <div className="max-w-5xl mx-auto">
              {/* Hero Section */}
              <HeroSection
                userName={userScope?.email?.split('@')[0] || 'there'}
                className="hero-section"
              />

              {/* Action Cards Grid */}
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ duration: 0.4, delay: 0.2 }}
                className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8"
              >
                <motion.div
                  initial={{ opacity: 0, y: 30 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{
                    duration: 0.5,
                    delay: 0.3,
                    ease: [0.2, 0.9, 0.2, 1],
                  }}
                >
                  <PremiumActionCard
                    title="Chat"
                    description="Start a conversation with AI to build workflows"
                    icon={MessageSquare}
                    onClick={() => handleActionClick('Chat')}
                    className="action-card-chat"
                  />
                </motion.div>

                <motion.div
                  initial={{ opacity: 0, y: 30 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{
                    duration: 0.5,
                    delay: 0.4,
                    ease: [0.2, 0.9, 0.2, 1],
                  }}
                >
                  <PremiumActionCard
                    title="Upload"
                    description="Upload documents to create process maps"
                    icon={Upload}
                    onClick={() => handleActionClick('Upload')}
                    className="action-card-upload"
                  />
                </motion.div>

                <motion.div
                  initial={{ opacity: 0, y: 30 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{
                    duration: 0.5,
                    delay: 0.5,
                    ease: [0.2, 0.9, 0.2, 1],
                  }}
                >
                  <PremiumActionCard
                    title="Screen Record"
                    description="Record your screen to capture workflows"
                    icon={Video}
                    onClick={() => handleActionClick('Screen Record')}
                    className="action-card-record"
                  />
                </motion.div>
              </motion.div>

              {/* Secondary rotating text carousel */}
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: 0.7, duration: 0.5 }}
                className="text-center mt-12"
              >
                <div className="h-7 flex items-center justify-center overflow-hidden">
                  <AnimatePresence mode="wait">
                    <motion.p
                      key={secondaryIndex}
                      initial={{ opacity: 0, y: 20 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -20 }}
                      transition={{
                        duration: 0.4,
                        ease: [0.2, 0.9, 0.2, 1],
                      }}
                      className="text-sm md:text-base font-normal px-4"
                      style={{ color: '#9CA3AF' }}
                    >
                      {secondaryPhrases[secondaryIndex]}
                    </motion.p>
                  </AnimatePresence>
                </div>
              </motion.div>
            </div>
          </div>
        </main>
      </div>

      {/* Guided Tour */}
      <GuidedTour run={showTour} onComplete={handleTourComplete} />
    </div>
  );
}
