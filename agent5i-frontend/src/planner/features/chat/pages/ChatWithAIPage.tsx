"use client";

import { useRouter } from 'next/navigation';
import ChatWithAI from '@/planner/features/chat/components/ChatWithAI';
import { ChatContextBoundary } from '@/planner/features/chat/components/ChatContextBoundary';

export default function ChatWithAIPage() {
  const router = useRouter();

  const handleBack = () => {
    router.push('/planner/dashboard');
  };

  return (
    <ChatContextBoundary>
      <ChatWithAI onBack={handleBack} />
    </ChatContextBoundary>
  );
}
