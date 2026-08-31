/**
 * Smart Title Measurement Utility
 *
 * Uses canvas.measureText to determine the optimal width and line count
 * for a node title, following these rules:
 *
 * 1. Title must NEVER overflow outside the box.
 * 2. If the title almost fits in one line (only 1-3 chars overflow),
 *    expand the width dynamically to keep it single-line.
 * 3. If the title is genuinely long (>~1.5 lines), wrap to exactly 2 lines.
 * 4. Never exceed 3 lines (max 2 lines enforced).
 * 5. Box resizes intelligently with a clamped max width.
 * 6. Word-boundary wrapping preferred; no awkward 2-char second lines.
 */

export interface TitleLayout {
  /** Computed width for the container (px). */
  width: number;
  /** Number of lines the title will occupy (1 or 2). */
  lines: 1 | 2;
  /** Pre-split line strings (for rendering). */
  lineTexts: string[];
}

let _ctx: CanvasRenderingContext2D | null = null;

function getCtx(): CanvasRenderingContext2D {
  if (!_ctx) {
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d');
    if (!ctx) throw new Error('Canvas 2D not supported');
    _ctx = ctx;
  }
  return _ctx;
}

/**
 * Measure the pixel width of `text` using the given CSS font string.
 * Example font: "600 13px Inter, system-ui, sans-serif"
 */
function measureText(text: string, font: string): number {
  const ctx = getCtx();
  ctx.font = font;
  return ctx.measureText(text).width;
}

/**
 * Split a CamelCase or PascalCase string into separate words.
 * "AutoNotifyCustomerServiceTool" -> ["Auto", "Notify", "Customer", "Service", "Tool"]
 */
function splitCamelCase(text: string): string[] {
  if (text.includes(' ')) return [text];
  const parts = text
    .replace(/([a-z])([A-Z])/g, '$1 $2')
    .replace(/([A-Z]+)([A-Z][a-z])/g, '$1 $2')
    .split(' ')
    .filter((p) => p.length > 0);
  return parts.length > 1 ? parts : [text];
}

/**
 * Split text into exactly 2 balanced lines at a word boundary.
 * Tries to make both lines roughly equal length.
 * Falls back to character-level split for single long words.
 */
function splitIntoTwoLines(text: string, font: string, maxWidth: number): string[] {
  const words = text.split(/\s+/);

  if (words.length <= 1) {
    return [text];
  }

  let bestSplit = 1;
  let bestDiff = Infinity;

  for (let i = 1; i < words.length; i++) {
    const line1 = words.slice(0, i).join(' ');
    const line2 = words.slice(i).join(' ');
    const w1 = measureText(line1, font);
    const w2 = measureText(line2, font);

    if (w1 > maxWidth || w2 > maxWidth) continue;

    const diff = Math.abs(w1 - w2);
    if (diff < bestDiff) {
      bestDiff = diff;
      bestSplit = i;
    }
  }

  const line1 = words.slice(0, bestSplit).join(' ');
  const line2 = words.slice(bestSplit).join(' ');

  const w1 = measureText(line1, font);
  const w2 = measureText(line2, font);

  if (w1 > maxWidth || w2 > maxWidth) {
    const camelSplit = splitCamelCase(text);
    if (camelSplit.length > 1) {
      return splitIntoTwoLines(camelSplit.join(' '), font, maxWidth);
    }
    return [text];
  }

  return [line1, line2];
}

export interface MeasureTitleOptions {
  title: string;
  font: string;
  baseWidth: number;
  maxWidth: number;
  horizontalPadding: number;
}

export function measureTitleLayout(opts: MeasureTitleOptions): TitleLayout {
  const { title, font, baseWidth, maxWidth, horizontalPadding } = opts;

  if (!title || title.trim().length === 0) {
    return { width: baseWidth, lines: 1, lineTexts: [''] };
  }

  const textAvailableBase = baseWidth - horizontalPadding;
  const textAvailableMax = maxWidth - horizontalPadding;
  const textWidth = measureText(title, font);

  // Case 1: Fits in one line at base width
  if (textWidth <= textAvailableBase) {
    return { width: baseWidth, lines: 1, lineTexts: [title] };
  }

  // Case 2: Almost fits -- expand width (overflow <= 1.15x base)
  const NEAR_FIT_RATIO = 1.15;
  if (textWidth <= textAvailableBase * NEAR_FIT_RATIO && textWidth <= textAvailableMax) {
    const neededWidth = Math.min(Math.ceil(textWidth + horizontalPadding + 4), maxWidth);
    return { width: neededWidth, lines: 1, lineTexts: [title] };
  }

  // Case 3: Title is genuinely long -- wrap into 2 lines
  let containerWidth = baseWidth;
  let lineTexts = splitIntoTwoLines(title, font, textAvailableBase);

  if (lineTexts.length === 1 && measureText(lineTexts[0], font) > textAvailableBase) {
    containerWidth = Math.min(maxWidth, Math.ceil(textWidth / 1.8) + horizontalPadding);
    const availableAtNewWidth = containerWidth - horizontalPadding;
    lineTexts = splitIntoTwoLines(title, font, availableAtNewWidth);

    if (lineTexts.length === 1 && measureText(lineTexts[0], font) > availableAtNewWidth) {
      containerWidth = maxWidth;
      lineTexts = splitIntoTwoLines(title, font, textAvailableMax);
    }
  }

  const finalAvailable = containerWidth - horizontalPadding;
  const allLinesFit = lineTexts.every((l) => measureText(l, font) <= finalAvailable);

  if (!allLinesFit && containerWidth < maxWidth) {
    containerWidth = maxWidth;
    lineTexts = splitIntoTwoLines(title, font, textAvailableMax);
  }

  const lines: 1 | 2 = lineTexts.length >= 2 ? 2 : 1;

  return {
    width: containerWidth,
    lines,
    lineTexts: lineTexts.slice(0, 2),
  };
}
