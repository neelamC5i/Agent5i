import { act } from 'react';
import { createRoot } from 'react-dom/client';
import type { ComponentProps, ReactElement } from 'react';
import { describe, expect, it, vi } from 'vitest';

import {
  PremiumSidebar,
  type ProjectItem,
} from '../PremiumSidebar';

(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;

const baseProps = {
  sidebarOpen: true,
  setSidebarOpen: vi.fn(),
  onNewProject: vi.fn(),
  onLibrary: vi.fn(),
  onProjectClick: vi.fn(),
  onRenameProject: vi.fn(),
  onDeleteProject: vi.fn(),
  searchQuery: '',
  setSearchQuery: vi.fn(),
};

function render(ui: ReactElement) {
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);

  act(() => {
    root.render(ui);
  });

  return {
    container,
    unmount: () => {
      act(() => root.unmount());
      container.remove();
    },
  };
}

function renderSidebar(
  projects: ProjectItem[],
  overrides: Partial<ComponentProps<typeof PremiumSidebar>> = {},
) {
  return render(
    <PremiumSidebar
      {...baseProps}
      {...overrides}
      projects={projects}
    />,
  );
}

describe('PremiumSidebar project history', () => {
  it('renders loading state inside the focusable history region', () => {
    const { container, unmount } = renderSidebar([], { isLoading: true });

    const region = container.querySelector(
      '[aria-label="Project history"]',
    ) as HTMLElement;

    expect(region).not.toBeNull();
    expect(region.tabIndex).toBe(0);
    expect(region.getAttribute('aria-busy')).toBe('true');
    expect(container.querySelector('[aria-label="Loading project history"]')).not.toBeNull();

    unmount();
  });

  it('renders empty search copy when no projects match', () => {
    const { container, unmount } = renderSidebar([], {
      searchQuery: 'missing',
    });

    expect(container.textContent).toContain('No projects match your search');
    unmount();
  });

  it('renders project rows with full long titles and year-inclusive date metadata only', () => {
    const longTitle =
      'A very long project title that should stay on one line instead of stretching the sidebar layout';
    const { container, unmount } = renderSidebar([
      {
        id: 'project-1',
        title: longTitle,
        conversationId: 'conversation-1',
        lastEditedAt: '2026-05-22T08:00:00.000Z',
        messageCount: 12,
      },
    ]);

    const title = container.querySelector(`[title="${longTitle}"]`) as HTMLElement;
    const openButton = container.querySelector(
      `button[aria-label="Open project ${longTitle}"]`,
    ) as HTMLButtonElement;
    const region = container.querySelector(
      '[aria-label="Project history"]',
    ) as HTMLElement;
    const timestamp = container.querySelector('time') as HTMLTimeElement;

    expect(title).not.toBeNull();
    expect(title.className).not.toContain('truncate');
    expect(title.textContent).toBe(longTitle);
    expect(openButton).not.toBeNull();
    expect(region.className).toContain('activity-history-scroll');
    expect(region.style.getPropertyValue('--activity-visible-items')).toBe('7');
    expect(timestamp).not.toBeNull();
    expect(timestamp.dateTime).toBe('2026-05-22T08:00:00.000Z');
    expect(timestamp.textContent).toBe('May 22, 2026');
    expect(container.textContent).not.toContain('12 msgs');
    expect(container.textContent).not.toContain('msg');

    unmount();
  });
});
