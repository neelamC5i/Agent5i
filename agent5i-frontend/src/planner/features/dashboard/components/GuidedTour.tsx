"use client";

import { useState } from 'react';
import { Joyride, STATUS } from 'react-joyride';
import type { EventData, Step } from 'react-joyride';

interface GuidedTourProps {
  run: boolean;
  onComplete: () => void;
}

/**
 * GuidedTour - Premium onboarding tour for new users
 * Uses react-joyride with custom styling to match Agent5I theme
 */
export function GuidedTour({ run, onComplete }: GuidedTourProps) {
  const [stepIndex, setStepIndex] = useState(0);

  const steps = [
    {
      target: 'body',
      content: (
        <div>
          <h2 className="text-xl font-bold mb-2" style={{ color: '#6C00FF' }}>
            Welcome to Agent5I! 🎉
          </h2>
          <p className="text-gray-700 leading-relaxed">
            Let&apos;s take a quick tour to help you get started with building automated workflows and process maps.
          </p>
        </div>
      ),
      placement: 'center',
    },
    {
      target: '.action-card-chat',
      content: (
        <div>
          <h3 className="text-lg font-semibold mb-2" style={{ color: '#6C00FF' }}>
            💬 Chat with AI
          </h3>
          <p className="text-gray-700 leading-relaxed">
            Start a conversation with our AI assistant to build custom workflows and process maps through natural language.
          </p>
        </div>
      ),
      placement: 'bottom',
    },
    {
      target: '.action-card-upload',
      content: (
        <div>
          <h3 className="text-lg font-semibold mb-2" style={{ color: '#6C00FF' }}>
            📄 Upload Documents
          </h3>
          <p className="text-gray-700 leading-relaxed">
            Upload your documents and let AI automatically generate process maps and workflows from your content.
          </p>
        </div>
      ),
      placement: 'bottom',
    },
    {
      target: '.action-card-record',
      content: (
        <div>
          <h3 className="text-lg font-semibold mb-2" style={{ color: '#6C00FF' }}>
            🎥 Screen Recording
          </h3>
          <p className="text-gray-700 leading-relaxed">
            Record your screen to capture existing workflows and convert them into automated processes.
          </p>
        </div>
      ),
      placement: 'bottom',
    },
    {
      target: '.sidebar-library',
      content: (
        <div>
          <h3 className="text-lg font-semibold mb-2" style={{ color: '#6C00FF' }}>
            📚 Browse Library
          </h3>
          <p className="text-gray-700 leading-relaxed">
            Explore pre-built workflow templates and process examples to jumpstart your automation journey.
          </p>
        </div>
      ),
      placement: 'right',
    },
    {
      target: '.sidebar-new-project',
      content: (
        <div>
          <h3 className="text-lg font-semibold mb-2" style={{ color: '#6C00FF' }}>
            ➕ Create Projects
          </h3>
          <p className="text-gray-700 leading-relaxed">
            Organize your workflows by creating new projects. Keep everything structured and easy to find.
          </p>
        </div>
      ),
      placement: 'right',
    },
    {
      target: '.project-log',
      content: (
        <div>
          <h3 className="text-lg font-semibold mb-2" style={{ color: '#6C00FF' }}>
            📁 Project Log
          </h3>
          <p className="text-gray-700 leading-relaxed">
            Access your previous projects here. Click on any project to share, export, or request changes.
          </p>
        </div>
      ),
      placement: 'right',
    },
    {
      target: 'body',
      content: (
        <div>
          <h2 className="text-xl font-bold mb-2" style={{ color: '#6C00FF' }}>
            You&apos;re all set! 🚀
          </h2>
          <p className="text-gray-700 leading-relaxed mb-3">
            You now know the basics of Agent5I. Start building your first workflow or explore the library for inspiration.
          </p>
          <p className="text-sm text-gray-500">
            You can restart this tour anytime from the help menu.
          </p>
        </div>
      ),
      placement: 'center',
    },
  ];

  const handleJoyrideCallback = (data: EventData) => {
    const { status, index, action, type } = data;
    
    console.log('Tour callback:', { status, index, action, type });
    
    const finishedStatuses: string[] = [STATUS.FINISHED, STATUS.SKIPPED];

    // Handle close button click
    if (action === 'close') {
      setStepIndex(0);
      onComplete();
      return;
    }

    if (finishedStatuses.includes(status)) {
      setStepIndex(0);
      onComplete();
      return;
    }

    // Handle step navigation
    if (type === 'step:after' || type === 'error:target_not_found') {
      if (action === 'next') {
        setStepIndex(index + 1);
      } else if (action === 'prev') {
        setStepIndex(index - 1);
      }
    }
  };

  return (
    <Joyride
      steps={steps as Step[]}
      run={run}
      continuous
      stepIndex={stepIndex}
      onEvent={handleJoyrideCallback}
      scrollToFirstStep
      options={{
        showProgress: true,
        buttons: ['back', 'close', 'primary', 'skip'],
        blockTargetInteraction: false,
        skipScroll: false,
        arrowColor: '#ffffff',
        backgroundColor: '#ffffff',
        overlayColor: 'rgba(0, 0, 0, 0.6)',
        primaryColor: '#6C00FF',
        textColor: '#0F1720',
        width: 400,
        zIndex: 10000,
      }}
      styles={{
        tooltip: {
          borderRadius: 20,
          padding: 24,
          fontSize: 15,
          boxShadow: '0 25px 50px -12px rgba(108, 0, 255, 0.25)',
        },
        tooltipContainer: {
          textAlign: 'left',
        },
        buttonPrimary: {
          background: 'linear-gradient(135deg, #6C00FF 0%, #5A00D9 100%)',
          borderRadius: 12,
          padding: '12px 24px',
          fontSize: 14,
          fontWeight: 600,
          boxShadow: '0 4px 12px rgba(108, 0, 255, 0.3)',
        },
        buttonBack: {
          color: '#6C00FF',
          marginRight: 12,
          fontSize: 14,
          fontWeight: 600,
        },
        buttonSkip: {
          color: '#6B7280',
          fontSize: 14,
        },
        beacon: {
          backgroundColor: '#6C00FF',
          borderColor: '#6C00FF',
        },
        beaconInner: {
          backgroundColor: '#6C00FF',
        },
        beaconOuter: {
          backgroundColor: 'rgba(108, 0, 255, 0.2)',
          borderColor: 'rgba(108, 0, 255, 0.2)',
        },
      }}
      locale={{
        back: 'Back',
        close: 'Close',
        last: 'Get Started!',
        next: 'Next',
        skip: 'Skip Tour',
      }}
    />
  );
}
