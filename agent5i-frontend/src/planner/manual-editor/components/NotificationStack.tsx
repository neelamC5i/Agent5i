"use client";

import React from 'react';
import { CheckCircle, AlertCircle, AlertTriangle } from 'lucide-react';

export interface SaveToast {
  show: boolean;
  success: boolean;
  message: string;
}

export interface ValidationToast {
  show: boolean;
  tone: 'success' | 'warning' | 'error';
  message: string;
}

export interface NotificationStackProps {
  saveNotification: SaveToast;
  validationNotification: ValidationToast;
}

/** Bottom-right toast stack; renders nothing when both toasts are hidden. */
export const NotificationStack: React.FC<NotificationStackProps> = ({
  saveNotification,
  validationNotification,
}) => (
  <>
    {saveNotification.show && (
      <div
        className={`fixed bottom-4 right-4 px-4 py-3 rounded-lg shadow-lg flex items-center gap-2 ${
          saveNotification.success ? 'bg-green-500 text-white' : 'bg-red-500 text-white'
        }`}
      >
        {saveNotification.success ? (
          <CheckCircle size={20} />
        ) : (
          <AlertCircle size={20} />
        )}
        <span>{saveNotification.message}</span>
      </div>
    )}

    {validationNotification.show && (
      <div
        className={`fixed bottom-20 right-4 px-4 py-3 rounded-lg shadow-lg flex items-center gap-2 ${
          validationNotification.tone === 'success'
            ? 'bg-green-500 text-white'
            : validationNotification.tone === 'warning'
              ? 'bg-yellow-500 text-white'
              : 'bg-red-500 text-white'
        }`}
      >
        {validationNotification.tone === 'success' ? (
          <CheckCircle size={20} />
        ) : validationNotification.tone === 'warning' ? (
          <AlertTriangle size={20} />
        ) : (
          <AlertCircle size={20} />
        )}
        <span>{validationNotification.message}</span>
      </div>
    )}
  </>
);

export default NotificationStack;
