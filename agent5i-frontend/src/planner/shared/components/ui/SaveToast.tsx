"use client";

import React, { useEffect, useState } from 'react';
import { CheckCircle, X } from 'lucide-react';

interface SaveToastProps {
  show: boolean;
  onClose: () => void;
  message?: string;
  duration?: number;
}

export const SaveToast: React.FC<SaveToastProps> = ({
  show,
  onClose,
  message = 'Project progress saved successfully',
  duration = 3000,
}) => {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    if (show) {
      setVisible(true);
      const timer = setTimeout(() => {
        setVisible(false);
        setTimeout(onClose, 300);
      }, duration);
      return () => clearTimeout(timer);
    }
  }, [show, duration, onClose]);

  if (!show && !visible) return null;

  return (
    <div className="fixed top-6 right-6 z-[9999]">
      <div
        className={`flex items-center gap-3 px-5 py-3 bg-green-600 text-white rounded-lg shadow-lg transition-all duration-300 ${
          visible ? 'opacity-100 translate-y-0' : 'opacity-0 -translate-y-2'
        }`}
      >
        <CheckCircle size={18} />
        <span className="text-sm font-medium">{message}</span>
        <button
          onClick={() => {
            setVisible(false);
            setTimeout(onClose, 300);
          }}
          className="ml-2 p-0.5 hover:bg-green-700 rounded transition-colors"
        >
          <X size={14} />
        </button>
      </div>
    </div>
  );
};

export default SaveToast;
