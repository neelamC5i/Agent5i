"use client";

import { useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { User } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
// TODO: Replace auth store integration — agent5i uses cookie-based auth, not Zustand auth store
// import { useAuthStore } from '@features/auth/store/authStore';
import { useUserScope } from '@/planner/shared/hooks/useUserScope';

interface ProfileHeaderProps {
  avatarInitial: string;
  onLogout?: () => void;
  actionButtons?: React.ReactNode;
}

export function ProfileHeader({ avatarInitial, onLogout, actionButtons }: ProfileHeaderProps) {
  const router = useRouter();
  // TODO: clearAuth was from useAuthStore((s) => s.clear) — handle logout via agent5i cookie-based auth
  const queryClient = useQueryClient();

  const { data: userScopeData, isLoading: loading } = useUserScope();
  const userEmail = userScopeData?.email ?? '';
  const isTenantAdmin = userScopeData?.is_tenant_admin ?? false;

  const [dropdownOpen, setDropdownOpen] = useState(false);

  const dropdownRef = useRef<HTMLDivElement>(null);
  const avatarRef = useRef<HTMLButtonElement>(null);

  // Click outside handler
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (
        dropdownOpen &&
        dropdownRef.current &&
        avatarRef.current &&
        !dropdownRef.current.contains(event.target as Node) &&
        !avatarRef.current.contains(event.target as Node)
      ) {
        setDropdownOpen(false);
      }
    }

    if (dropdownOpen) {
      document.addEventListener('mousedown', handleClickOutside);
    }

    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, [dropdownOpen]);

  // Escape key handler
  useEffect(() => {
    function handleEscapeKey(event: KeyboardEvent) {
      if (event.key === 'Escape' && dropdownOpen) {
        setDropdownOpen(false);
      }
    }

    if (dropdownOpen) {
      document.addEventListener('keydown', handleEscapeKey);
    }

    return () => {
      document.removeEventListener('keydown', handleEscapeKey);
    };
  }, [dropdownOpen]);

  const handleLogout = () => {
    queryClient.clear();
    // TODO: clearAuth() was called here — implement logout via agent5i cookie-based auth
    localStorage.removeItem('demo_mode');
    if (onLogout) {
      onLogout();
    }
    router.push('/login');
  };

  const toggleDropdown = () => {
    setDropdownOpen(!dropdownOpen);
  };

  if (loading) {
    return (
      <header className="bg-white border-b border-gray-200 px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-gray-200 rounded-lg animate-pulse" />
            <div className="h-6 w-24 bg-gray-200 rounded animate-pulse" />
          </div>
          <div className="flex items-center gap-3">
            <div className="h-8 w-32 bg-gray-200 rounded-full animate-pulse" />
            <div className="w-10 h-10 bg-gray-200 rounded-full animate-pulse" />
          </div>
        </div>
      </header>
    );
  }

  return (
    <header className="bg-white border-b border-gray-200 px-6 py-4">
      <div className="flex items-center justify-between max-w-screen-2xl mx-auto">
        {/* Left Section */}
        <div className="flex items-center gap-3">
          {/* Icon */}
          <div className="w-10 h-10 bg-primary-500 rounded-lg flex items-center justify-center">
            <svg
              className="w-6 h-6 text-white"
              viewBox="0 0 24 24"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
            >
              <path
                d="M3 21V9L12 3L21 9V21H14V14H10V21H3Z"
                fill="currentColor"
                opacity="0.9"
              />
            </svg>
          </div>

          {/* Title */}
          <div>
            <h1 className="text-xl font-bold text-gray-950">Planner</h1>
          </div>
        </div>

        {/* Right Section */}
        <div className="flex items-center gap-3">
          {/* Tenant Admin Badge */}
          {isTenantAdmin && (
            <div className="inline-flex items-center gap-1.5 rounded-full bg-gray-200 px-3 py-1.5 text-xs font-medium text-gray-700 border border-gray-300">
              <User className="w-3.5 h-3.5" />
              <span>Tenant Admin</span>
            </div>
          )}

          {/* Optional Action Buttons */}
          {actionButtons}

          {/* Avatar with Dropdown */}
          <div className="relative">
            <button
              ref={avatarRef}
              onClick={toggleDropdown}
              className="w-10 h-10 bg-primary-500 text-white rounded-full flex items-center justify-center font-semibold text-sm hover:bg-primary-700 transition-colors focus:outline-none focus:ring-2 focus:ring-primary-500 focus:ring-offset-2"
              aria-label="User menu"
              aria-expanded={dropdownOpen}
            >
              {avatarInitial.toUpperCase()}
            </button>

            {/* Dropdown Menu */}
            {dropdownOpen && (
              <div
                ref={dropdownRef}
                className={`absolute right-0 mt-2 w-64 bg-white rounded-lg shadow-lg border border-gray-200 py-2 z-50 transition-all duration-150 ease-out ${
                  dropdownOpen ? 'opacity-100 scale-100' : 'opacity-0 scale-95'
                }`}
              >
                {/* User Email */}
                <div className="px-4 py-3 border-b border-gray-200">
                  <p className="text-xs text-gray-500">Signed in as</p>
                  <p className="text-sm font-medium text-gray-950 mt-1 truncate">
                    {userEmail || 'Loading...'}
                  </p>
                </div>

                {/* Logout Option */}
                <button
                  onClick={handleLogout}
                  className="w-full text-left px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 transition-colors focus:outline-none focus:bg-gray-100"
                >
                  Logout
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
}
