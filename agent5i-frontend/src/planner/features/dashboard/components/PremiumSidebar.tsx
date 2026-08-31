"use client";

import { useState, useRef, useEffect, type MouseEvent } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Library,
  Search,
  Plus,
  X,
  Folder,
  Info,
  Pencil,
  Trash2,
  Check,
  MessageSquare,
  Loader2,
} from 'lucide-react';
import { ActivityHistoryPanel } from '@/planner/shared/components/ui/ActivityHistoryPanel';

export interface ProjectItem {
  id: string;
  title: string;
  conversationId: string;
  updatedAt?: string;
  /**
   * ISO timestamp bumped only on real edits (chat blueprint write, editor
   * save, rename). Falls back to `updatedAt` for rows backfilled before this
   * column existed. Surfaced as a "last edited" label in the sidebar (PR 5).
   */
  lastEditedAt?: string;
  hasBlueprint?: boolean;
  hasReimaginedBlueprint?: boolean;
  messageCount?: number;
  isActive?: boolean;
}

export interface PremiumSidebarProps {
  sidebarOpen: boolean;
  setSidebarOpen: (open: boolean) => void;
  onNewProject: () => void;
  onLibrary: () => void;
  onProjectClick: (project: ProjectItem) => void;
  onRenameProject: (conversationId: string, newTitle: string) => void;
  onDeleteProject: (conversationId: string) => void;
  searchQuery: string;
  setSearchQuery: (query: string) => void;
  projects: ProjectItem[];
  isLoading?: boolean;
}

function formatProjectTimestamp(value?: string) {
  if (!value) return null;

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;

  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  }).format(date);
}

export function PremiumSidebar({
  sidebarOpen,
  setSidebarOpen,
  onNewProject,
  onLibrary,
  onProjectClick,
  onRenameProject,
  onDeleteProject,
  searchQuery,
  setSearchQuery,
  projects,
  isLoading = false,
}: PremiumSidebarProps) {
  const [showLibraryTooltip, setShowLibraryTooltip] = useState(false);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState('');
  const renameInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (renamingId && renameInputRef.current) {
      renameInputRef.current.focus();
      renameInputRef.current.select();
    }
  }, [renamingId]);

  const startRename = (project: ProjectItem, e: MouseEvent<HTMLButtonElement>) => {
    e.stopPropagation();
    setRenamingId(project.conversationId);
    setRenameValue(project.title || '');
  };

  const commitRename = () => {
    if (renamingId && renameValue.trim()) {
      onRenameProject(renamingId, renameValue.trim());
    }
    setRenamingId(null);
  };

  const filteredProjects = projects.filter((p) =>
    (p.title || '').toLowerCase().includes(searchQuery.toLowerCase()),
  );

  return (
    <>
      {/* Mobile Overlay */}
      <AnimatePresence>
        {sidebarOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="fixed inset-0 bg-black/40 backdrop-blur-sm z-30 lg:hidden"
            onClick={() => setSidebarOpen(false)}
          />
        )}
      </AnimatePresence>

      {/* Sidebar */}
      <aside
        className={`
          fixed lg:static inset-y-0 left-16 z-40
          w-72 bg-white
          transform transition-transform duration-300 ease-in-out
          ${sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}
          flex flex-col
        `}
        style={{
          borderRight: '1px solid rgba(0, 0, 0, 0.06)',
          boxShadow: '4px 0 24px rgba(0, 0, 0, 0.03)',
        }}
      >
        {/* Mobile Close */}
        <div className="p-5 border-b border-gray-100 lg:hidden flex justify-end">
          <motion.button
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.9 }}
            onClick={() => setSidebarOpen(false)}
            className="p-2 rounded-xl hover:bg-gray-100 transition-colors"
          >
            <X className="w-5 h-5 text-gray-400" />
          </motion.button>
        </div>

        {/* Sidebar Content */}
        <div className="hide-scrollbar flex-1 overflow-y-auto p-5 space-y-6">
          {/* New Project Button */}
          <motion.button
            whileHover={{ scale: 1.02, y: -1 }}
            whileTap={{ scale: 0.98 }}
            onClick={onNewProject}
            className="sidebar-new-project w-full flex items-center justify-center gap-2 px-5 py-3.5 text-white rounded-2xl text-sm font-semibold transition-all"
            style={{
              background: 'linear-gradient(135deg, #6C00FF 0%, #5A00D9 100%)',
              boxShadow:
                '0 8px 24px -4px rgba(108, 0, 255, 0.35), inset 0 1px 0 rgba(255,255,255,0.15)',
            }}
          >
            <Plus className="w-4 h-4" />
            New Project
          </motion.button>

          {/* Search */}
          <div className="relative">
            <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
            <input
              type="text"
              placeholder="Search project"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-11 pr-4 py-3 rounded-xl text-sm transition-all"
              style={{
                background: '#F5F7FA',
                border: '1px solid transparent',
                outline: 'none',
              }}
              onFocus={(e) => {
                e.target.style.background = '#FFFFFF';
                e.target.style.border = '1px solid rgba(108, 0, 255, 0.3)';
                e.target.style.boxShadow = '0 0 0 3px rgba(108, 0, 255, 0.1)';
              }}
              onBlur={(e) => {
                e.target.style.background = '#F5F7FA';
                e.target.style.border = '1px solid transparent';
                e.target.style.boxShadow = 'none';
              }}
            />
          </div>

          {/* Divider */}
          <div className="h-px bg-gradient-to-r from-transparent via-gray-200 to-transparent" />

          {/* Library */}
          <div className="sidebar-library relative">
            <motion.button
              whileHover={{ x: 4 }}
              onClick={onLibrary}
              className="w-full flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium transition-all hover:bg-gray-50"
              style={{ color: '#374151' }}
            >
              <div
                className="w-8 h-8 rounded-lg flex items-center justify-center"
                style={{ background: 'rgba(108, 0, 255, 0.08)' }}
              >
                <Library className="w-4 h-4" style={{ color: '#6C00FF' }} />
              </div>
              <span>Library</span>
              <motion.span
                role="button"
                tabIndex={0}
                onMouseEnter={() => setShowLibraryTooltip(true)}
                onMouseLeave={() => setShowLibraryTooltip(false)}
                onClick={(e) => {
                  e.stopPropagation();
                  setShowLibraryTooltip(!showLibraryTooltip);
                }}
                whileHover={{ scale: 1.1 }}
                whileTap={{ scale: 0.9 }}
                className="ml-auto p-1 rounded-lg hover:bg-gray-100 transition-colors cursor-pointer"
              >
                <Info className="w-4 h-4 text-gray-400" />
              </motion.span>
            </motion.button>

            {/* Tooltip */}
            <AnimatePresence>
              {showLibraryTooltip && (
                <motion.div
                  initial={{ opacity: 0, y: -5 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -5 }}
                  transition={{ duration: 0.2 }}
                  className="absolute left-0 right-0 mx-4 mt-2 p-3 rounded-xl text-xs z-50"
                  style={{
                    background: 'linear-gradient(135deg, #6C00FF 0%, #5A00D9 100%)',
                    boxShadow: '0 8px 24px -4px rgba(108, 0, 255, 0.4)',
                    color: 'white',
                  }}
                >
                  Browse pre-built workflow templates and process examples to
                  jumpstart your automation
                  <div
                    className="absolute -top-1 left-8 w-2 h-2 rotate-45"
                    style={{ background: '#6C00FF' }}
                  />
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* Divider */}
          <div className="h-px bg-gradient-to-r from-transparent via-gray-200 to-transparent" />

          {/* Project Log */}
          <ActivityHistoryPanel
            ariaLabel="Project history"
            className="project-log"
            itemHeight="3.5rem"
            itemGap="0.25rem"
            isEmpty={filteredProjects.length === 0}
            isLoading={isLoading}
            listClassName="space-y-1 pr-1"
            scrollClassName="hide-scrollbar"
            loadingState={
              <div
                aria-label="Loading project history"
                className="flex items-center justify-center py-8"
              >
                <Loader2 className="w-5 h-5 text-gray-400 animate-spin" />
              </div>
            }
            maxVisibleItems={7}
            title={
              <h3
                className="px-3 text-xs font-semibold uppercase tracking-wider"
                style={{ color: '#9CA3AF' }}
              >
                Project Log
              </h3>
            }
            emptyState={
              <div className="flex flex-col items-center py-8 text-center px-4">
                <MessageSquare className="w-8 h-8 text-gray-300 mb-2" />
                <p className="text-xs text-gray-400">
                  {searchQuery
                    ? 'No projects match your search'
                    : 'No projects yet. Start a new conversation!'}
                </p>
              </div>
            }
          >
            {filteredProjects.map((project) => {
              const projectTitle = project.title || 'Untitled';
              const timestamp = project.lastEditedAt ?? project.updatedAt;
              const timestampLabel = formatProjectTimestamp(timestamp);

              return (
                <div key={project.id} className="group relative rounded-xl">
                  {renamingId === project.conversationId ? (
                    /* Inline rename input */
                    <div className="flex min-h-[3.5rem] items-center gap-2 px-4 py-2">
                      <input
                        ref={renameInputRef}
                        value={renameValue}
                        onChange={(e) => setRenameValue(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') commitRename();
                          if (e.key === 'Escape') setRenamingId(null);
                        }}
                        onBlur={commitRename}
                        className="min-w-0 flex-1 rounded-lg border border-purple-300 px-2 py-1 text-sm outline-none focus:ring-2 focus:ring-purple-200"
                      />
                      <motion.button
                        type="button"
                        aria-label="Save project name"
                        whileTap={{ scale: 0.9 }}
                        onMouseDown={(e) => {
                          e.preventDefault();
                          commitRename();
                        }}
                        className="rounded-lg p-1 hover:bg-gray-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-purple-200"
                      >
                        <Check className="w-4 h-4 text-green-600" />
                      </motion.button>
                    </div>
                  ) : (
                    /* Normal project row */
                    <div className="relative rounded-xl transition-colors hover:bg-gray-50">
                      <motion.button
                        type="button"
                        aria-label={`Open project ${projectTitle}`}
                        whileHover={{ x: 4 }}
                        onClick={() => onProjectClick(project)}
                        className="flex min-h-[3.5rem] w-full min-w-0 items-center gap-3 rounded-xl px-4 py-2.5 pr-16 text-left text-sm transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-purple-200"
                        style={{ color: '#374151' }}
                      >
                        <div
                          className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-lg transition-colors group-hover:bg-gray-100"
                          style={{ background: '#F5F7FA' }}
                        >
                          <Folder className="w-4 h-4 text-gray-400 transition-colors group-hover:text-gray-600" />
                        </div>
                        <div className="flex min-w-0 flex-1 flex-col">
                          <span
                            className="block max-w-full whitespace-normal font-medium leading-5 [overflow-wrap:anywhere]"
                            title={projectTitle}
                          >
                            {projectTitle}
                          </span>
                          {timestampLabel && timestamp && (
                            <span className="mt-0.5 flex min-w-0 items-center gap-1.5 text-[11px] leading-4 text-gray-400">
                              <time dateTime={timestamp}>
                                {timestampLabel}
                              </time>
                            </span>
                          )}
                        </div>
                      </motion.button>

                      {/* Action icons (visible on hover or keyboard focus) */}
                      <div className="absolute right-2 top-1/2 flex -translate-y-1/2 items-center gap-1 opacity-0 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100">
                        <motion.button
                          type="button"
                          aria-label={`Rename ${projectTitle}`}
                          whileHover={{ scale: 1.15 }}
                          whileTap={{ scale: 0.9 }}
                          onClick={(e) => startRename(project, e)}
                          className="rounded-lg p-1 hover:bg-gray-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-purple-200"
                        >
                          <Pencil className="w-3.5 h-3.5 text-gray-400" />
                        </motion.button>
                        <motion.button
                          type="button"
                          aria-label={`Delete ${projectTitle}`}
                          whileHover={{ scale: 1.15 }}
                          whileTap={{ scale: 0.9 }}
                          onClick={(e) => {
                            e.stopPropagation();
                            onDeleteProject(project.conversationId);
                          }}
                          className="rounded-lg p-1 hover:bg-red-50 focus:outline-none focus-visible:ring-2 focus-visible:ring-red-100"
                        >
                          <Trash2 className="w-3.5 h-3.5 text-gray-400 transition-colors hover:text-red-500" />
                        </motion.button>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </ActivityHistoryPanel>
        </div>
      </aside>
    </>
  );
}
