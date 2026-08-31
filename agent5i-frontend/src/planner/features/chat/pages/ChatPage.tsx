"use client";

import { useState } from 'react';
import { Zap } from 'lucide-react';

import { PremiumPromptInput } from '@/planner/features/chat/components/PremiumPromptInput';
import { ChatMessage } from '@/planner/features/chat/components/ChatMessage';
import { useUserScope } from '@/planner/shared/hooks/useUserScope';

interface Message {
  id: string;
  type: 'ai' | 'user';
  content: string;
}

const sampleMessages: Message[] = [
  {
    id: '1',
    type: 'ai',
    content: "I'm your AI Assistant. Let's build a workflow together. Describe a process you'd like to automate."
  },
  {
    id: '2',
    type: 'user',
    content: 'I need an employee onboarding workflow that includes document collection, IT setup, and orientation scheduling.'
  },
  {
    id: '3',
    type: 'ai',
    content: "I've created an initial workflow with Start node, followed by Document Collection, IT Setup, and Orientation Scheduling steps. Would you like to add conditional logic or parallel processes?"
  }
];

export default function Chat() {
  const { isLoading: loading } = useUserScope();
  const [messages, setMessages] = useState<Message[]>(sampleMessages);
  const [inputValue, setInputValue] = useState('');

  const handleSendMessage = () => {
    if (!inputValue.trim()) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      type: 'user',
      content: inputValue,
    };

    setMessages(prev => [...prev, userMessage]);
    setInputValue('');
  };

  if (loading) {
    return (
      <div className="h-[calc(100vh-56px)] flex items-center justify-center bg-gray-50">
        <p className="text-sm text-gray-500">Loading…</p>
      </div>
    );
  }

  return (
    <div className="min-h-[calc(100vh-56px)] bg-gray-50">
      {/* Subheading */}
      <div className="bg-white border-b border-gray-200 px-8 py-4">
        <p className="text-sm text-gray-600 italic">
          The interactive editor is under development. You can view a sample workflow below.
        </p>
      </div>

      {/* Main Content */}
      <div className="flex h-[calc(100vh-140px)] min-h-0 overflow-hidden">
        {/* Left Section: AI Assistant Chat */}
        <div className="flex-1 min-w-0 border-r border-gray-200 flex flex-col bg-white overflow-hidden">
          <div className="p-6 border-b border-gray-200">
            <h2 className="text-lg font-semibold text-gray-950">AI Assistant</h2>
          </div>

          {/* Chat Messages */}
          <div className="flex-1 overflow-y-auto">
            {messages.map((message) => (
              <ChatMessage
                key={message.id}
                type={message.type}
                content={message.content}
              />
            ))}
          </div>

          {/* Input Area */}
          <div className="border-t border-gray-200">
            <PremiumPromptInput
              value={inputValue}
              onChange={setInputValue}
              onSubmit={handleSendMessage}
              placeholder="Describe your workflow..."
              isLoading={false}
            />
          </div>
        </div>

        {/* Right Section: Live Workflow Preview */}
        <div className="flex-1 min-w-0 flex flex-col bg-gray-50 overflow-hidden">
          <div className="p-6 border-b border-gray-200 bg-white">
            <h2 className="text-lg font-semibold text-gray-950">Live Workflow Preview</h2>
            <p className="text-xs text-gray-600 mt-1">Auto-generated from your conversation</p>
          </div>

          {/* Workflow Diagram */}
          <div className="flex-1 overflow-auto p-8">
            <div className="max-w-2xl mx-auto">
              {/* Start Node */}
              <div className="flex justify-center mb-4">
                <div className="w-16 h-16 rounded-full bg-teal-500 flex items-center justify-center text-white font-semibold shadow-md">
                  Start
                </div>
              </div>

              {/* Connector */}
              <div className="flex justify-center mb-4">
                <div className="w-0.5 h-6 bg-gray-300"></div>
              </div>

              {/* Document Node */}
              <div className="flex justify-center mb-4">
                <div className="bg-primary-500 text-white rounded-lg px-6 py-3 shadow-md font-medium">
                  Document
                </div>
              </div>

              {/* Connector */}
              <div className="flex justify-center mb-4">
                <div className="w-0.5 h-6 bg-gray-300"></div>
              </div>

              {/* IT Setup Node */}
              <div className="flex justify-center mb-4">
                <div className="bg-primary-500 text-white rounded-lg px-6 py-3 shadow-md font-medium">
                  IT Setup
                </div>
              </div>

              {/* Connector */}
              <div className="flex justify-center mb-4">
                <div className="w-0.5 h-6 bg-gray-300"></div>
              </div>

              {/* Approved? Conditional Node - Diamond Shape */}
              <div className="flex justify-center mb-4">
                <div className="bg-orange-500 text-white shadow-md font-medium w-20 h-20 transform rotate-45 flex items-center justify-center">
                  <span className="transform -rotate-45 text-xs font-semibold">Approved?</span>
                </div>
              </div>

              {/* Branching Paths */}
              <div className="relative mb-4 min-h-[140px]">
                {/* Yes Path - Right Branch */}
                <div className="absolute left-1/2 top-0 ml-[60px]">
                  <div className="flex flex-col items-start">
                    <div className="w-32 h-0.5 bg-gray-300 mb-3"></div>
                    <div className="bg-primary-500 text-white rounded-lg px-4 py-2 shadow-md font-medium text-sm">
                      Orientation Scheduling
                    </div>
                  </div>
                </div>

                {/* No Path - Down Branch */}
                <div className="absolute left-1/2 top-0 flex flex-col items-center -ml-10">
                  <div className="w-0.5 h-20 bg-gray-300 mb-3"></div>
                  <div className="bg-primary-500 text-white rounded-lg px-4 py-2 shadow-md font-medium text-sm flex items-center gap-2">
                    <Zap className="w-4 h-4" />
                    Send Welcome
                  </div>
                </div>
              </div>

              {/* Connector to Complete (from Send Welcome) */}
              <div className="flex justify-center mb-4">
                <div className="w-0.5 h-6 bg-gray-300"></div>
              </div>

              {/* Complete Node */}
              <div className="flex justify-center">
                <div className="w-16 h-16 rounded-full bg-teal-500 flex items-center justify-center text-white font-semibold shadow-md">
                  Complete
                </div>
              </div>
            </div>
          </div>

          {/* Footer Note */}
          <div className="p-6 border-t border-gray-200 bg-white">
            <p className="text-xs text-gray-500 italic text-center">
              Editing, Dragging and branching will be available soon.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
