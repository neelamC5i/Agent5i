"use client";

import React, { useEffect, useState } from 'react';

export interface StatusBannerProps {
  message: string | null;
  variant: 'success' | 'error';
  autoDismissMs?: number;
  onDismiss?: () => void;
  className?: string;
}

const STYLES = {
  success: 'border-success-500/30 bg-success-500/5 text-success-500',
  error: 'border-error-500/30 bg-error-500/5 text-error-500',
} as const;

export function StatusBanner({
  message,
  variant,
  autoDismissMs,
  onDismiss,
  className = '',
}: StatusBannerProps) {
  const [visible, setVisible] = useState(!!message);

  useEffect(() => {
    if (!message) {
      setVisible(false);
      return;
    }
    setVisible(true);
    if (autoDismissMs && autoDismissMs > 0) {
      const timer = setTimeout(() => {
        setVisible(false);
        onDismiss?.();
      }, autoDismissMs);
      return () => clearTimeout(timer);
    }
  }, [message, autoDismissMs, onDismiss]);

  if (!message || !visible) return null;

  return (
    <div
      className={`rounded-md border px-3 py-2 text-sm ${STYLES[variant]} ${className}`}
      role={variant === 'error' ? 'alert' : 'status'}
    >
      {message}
    </div>
  );
}
