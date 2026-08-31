import type { CSSProperties, ReactNode } from 'react';

interface ActivityHistoryPanelProps {
  ariaLabel: string;
  children?: ReactNode;
  className?: string;
  emptyState?: ReactNode;
  header?: ReactNode;
  isEmpty?: boolean;
  isLoading?: boolean;
  itemGap?: string;
  itemHeight?: string;
  listClassName?: string;
  loadingState?: ReactNode;
  maxVisibleItems?: number;
  scrollClassName?: string;
  title?: ReactNode;
}

type ActivityHistoryStyle = CSSProperties & {
  '--activity-item-gap': string;
  '--activity-item-height': string;
  '--activity-visible-items': string;
  maxHeight: string;
};

const DEFAULT_ITEM_GAP = '0.25rem';
const DEFAULT_ITEM_HEIGHT = '3.25rem';
const DEFAULT_VISIBLE_ITEMS = 7;

function classes(...values: Array<string | false | null | undefined>) {
  return values.filter(Boolean).join(' ');
}

function buildMaxHeight(visibleItems: number) {
  const count = Math.max(1, Math.floor(visibleItems));
  const itemTerms = Array.from(
    { length: count },
    () => 'var(--activity-item-height)',
  );
  const gapTerms = Array.from(
    { length: Math.max(count - 1, 0) },
    () => 'var(--activity-item-gap)',
  );

  return `calc(${[...itemTerms, ...gapTerms].join(' + ')})`;
}

export function ActivityHistoryPanel({
  ariaLabel,
  children,
  className = '',
  emptyState = null,
  header,
  isEmpty = false,
  isLoading = false,
  itemGap = DEFAULT_ITEM_GAP,
  itemHeight = DEFAULT_ITEM_HEIGHT,
  listClassName = '',
  loadingState = null,
  maxVisibleItems = DEFAULT_VISIBLE_ITEMS,
  scrollClassName = '',
  title,
}: ActivityHistoryPanelProps) {
  const visibleItems = Math.max(1, Math.floor(maxVisibleItems));
  const scrollStyle: ActivityHistoryStyle = {
    '--activity-item-gap': itemGap,
    '--activity-item-height': itemHeight,
    '--activity-visible-items': String(visibleItems),
    maxHeight: buildMaxHeight(visibleItems),
  };

  const content = isLoading ? (
    loadingState
  ) : isEmpty ? (
    emptyState
  ) : (
    <div className={listClassName}>{children}</div>
  );

  return (
    <section className={classes('min-w-0', className)}>
      {header ?? (title ? <div className="mb-3">{title}</div> : null)}
      <div
        role="region"
        aria-label={ariaLabel}
        aria-busy={isLoading || undefined}
        tabIndex={0}
        className={classes(
          'activity-history-scroll min-w-0 overflow-y-auto scroll-smooth overscroll-contain focus:outline-none focus-visible:ring-2 focus-visible:ring-purple-200 focus-visible:ring-offset-2',
          scrollClassName,
        )}
        style={scrollStyle}
      >
        {content}
      </div>
    </section>
  );
}

export default ActivityHistoryPanel;
