"use client";

/**
 * SmartNodeTitle -- A React component that renders a node title with
 * intelligent width calculation and line management.
 */

import React, { useMemo } from 'react';
import { measureTitleLayout, type TitleLayout } from './measureTitle';

export interface SmartNodeTitleProps {
  title: string;
  font: string;
  baseWidth: number;
  maxWidth: number;
  horizontalPadding: number;
  color?: string;
  fontSize?: number;
  className?: string;
  onWidthChange?: (width: number) => void;
}

const SmartNodeTitle: React.FC<SmartNodeTitleProps> = ({
  title,
  font,
  baseWidth,
  maxWidth,
  horizontalPadding,
  color = '#334155',
  fontSize = 14,
  className = '',
  onWidthChange,
}) => {
  const layout: TitleLayout = useMemo(() => {
    const result = measureTitleLayout({
      title,
      font,
      baseWidth,
      maxWidth,
      horizontalPadding,
    });

    if (onWidthChange && result.width !== baseWidth) {
      setTimeout(() => onWidthChange(result.width), 0);
    }

    return result;
  }, [title, font, baseWidth, maxWidth, horizontalPadding]);

  const lineHeight = Math.round(fontSize * 1.35);

  return (
    <div
      className={className}
      style={{
        color,
        fontSize: `${fontSize}px`,
        fontWeight: 600,
        lineHeight: `${lineHeight}px`,
        overflow: 'hidden',
        wordBreak: 'break-word',
        maxHeight: `${lineHeight * 2}px`,
        marginBottom: '4px',
      }}
    >
      {layout.lines === 1 ? (
        <span style={{ whiteSpace: 'nowrap' }}>{layout.lineTexts[0]}</span>
      ) : (
        layout.lineTexts.map((line, i) => (
          <div key={i} style={{ whiteSpace: 'nowrap' }}>
            {line}
          </div>
        ))
      )}
    </div>
  );
};

export default SmartNodeTitle;

/**
 * Hook version for cases where you need the layout data
 * to control the parent container width.
 */
export function useSmartTitleLayout(
  title: string,
  font: string,
  baseWidth: number,
  maxWidth: number,
  horizontalPadding: number,
): TitleLayout {
  return useMemo(
    () =>
      measureTitleLayout({
        title,
        font,
        baseWidth,
        maxWidth,
        horizontalPadding,
      }),
    [title, font, baseWidth, maxWidth, horizontalPadding],
  );
}
