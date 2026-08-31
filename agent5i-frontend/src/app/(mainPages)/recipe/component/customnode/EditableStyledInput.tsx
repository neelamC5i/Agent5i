"use client";

import React, { useRef, useState, useEffect, useCallback, useMemo } from "react";
import { X } from "lucide-react";

interface EditableStyledInputProps {
  value?: string;
  onChange?: (value: string) => void;
  placeholder?: string;
  disabled?: boolean;
  previousSteps?: any[];
  currentStep?: number;
}

/** Split value into text and chip segments for display mode */
function tokenize(text: string, valid: Set<string>) {
  const result: Array<{ type: "text"; value: string } | { type: "chip"; step: string }> = [];
  if (!text) return result;
  const re = /#(\d+)/g;
  let last = 0;
  let m: RegExpExecArray | null;
  while ((m = re.exec(text)) !== null) {
    if (!valid.has(m[1])) continue;
    if (m.index > last) result.push({ type: "text", value: text.slice(last, m.index) });
    result.push({ type: "chip", step: m[1] });
    last = m.index + m[0].length;
  }
  if (last < text.length) result.push({ type: "text", value: text.slice(last) });
  return result;
}

const EditableStyledInput: React.FC<EditableStyledInputProps> = ({
  value = "",
  onChange,
  placeholder = "",
  disabled = false,
  previousSteps = [],
  currentStep,
}) => {
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);
  const [editing, setEditing] = useState(false);
  const [showDropdown, setShowDropdown] = useState(false);
  const [filterText, setFilterText] = useState("");
  const [hashPos, setHashPos] = useState(-1);

  // All valid step numbers: all steps from 1 to currentStep-1
  const valid = useMemo(() => {
    const s = new Set<string>();
    if (currentStep && currentStep > 1) {
      for (let i = 1; i < currentStep; i++) s.add(String(i));
    } else {
      // Fallback to previousSteps if currentStep not provided
      previousSteps?.forEach((ps: any) => {
        const n = ps?.data?.step?.toString();
        if (n) s.add(n);
      });
    }
    return s;
  }, [currentStep, previousSteps]);

  const tokens = useMemo(() => tokenize(value, valid), [value, valid]);

  // Steps available in the dropdown
  const allSteps = useMemo(() => {
    const steps: Array<{ step: number }> = [];
    if (currentStep && currentStep > 1) {
      for (let i = 1; i < currentStep; i++) steps.push({ step: i });
    } else {
      previousSteps?.forEach((ps: any) => {
        const n = ps?.data?.step;
        if (n != null) steps.push({ step: Number(n) });
      });
    }
    return steps;
  }, [currentStep, previousSteps]);

  const filteredSteps = useMemo(() => {
    if (!allSteps.length) return [];
    return allSteps.filter((s) => {
      return String(s.step).startsWith(filterText);
    });
  }, [allSteps, filterText]);

  // Auto-resize textarea
  useEffect(() => {
    if (!editing) return;
    const ta = textareaRef.current;
    if (!ta) return;
    ta.style.height = "0";
    ta.style.height = `${ta.scrollHeight}px`;
  }, [value, editing]);

  // Focus textarea when entering edit mode
  useEffect(() => {
    if (editing && textareaRef.current) {
      const ta = textareaRef.current;
      ta.focus();
      ta.selectionStart = ta.value.length;
      ta.selectionEnd = ta.value.length;
    }
  }, [editing]);

  const handleChange = useCallback(
    (e: React.ChangeEvent<HTMLTextAreaElement>) => {
      if (disabled) return;
      const newVal = e.target.value;
      const cursor = e.target.selectionStart ?? newVal.length;
      const before = newVal.slice(0, cursor);
      const lastHash = before.lastIndexOf("#");

      if (lastHash !== -1) {
        const afterHash = before.slice(lastHash + 1);
        if (/^\d*$/.test(afterHash)) {
          setShowDropdown(true);
          setHashPos(lastHash);
          setFilterText(afterHash);
          onChange?.(newVal);
          return;
        }
      }

      setShowDropdown(false);
      setHashPos(-1);
      setFilterText("");
      onChange?.(newVal);
    },
    [disabled, onChange],
  );

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
      if (disabled) return;
      if (showDropdown && e.key === "Escape") {
        e.preventDefault();
        setShowDropdown(false);
      }
    },
    [disabled, showDropdown],
  );

  const insertStep = useCallback(
    (stepNum: string) => {
      if (hashPos < 0) return;
      const ta = textareaRef.current;
      const cursor = ta?.selectionStart ?? value.length;
      const before = value.slice(0, hashPos);
      const after = value.slice(cursor);
      const newVal = `${before}#${stepNum}${after}`;

      onChange?.(newVal);
      setShowDropdown(false);
      setHashPos(-1);
      setFilterText("");

      requestAnimationFrame(() => {
        if (ta) {
          const pos = hashPos + 1 + stepNum.length;
          ta.selectionStart = pos;
          ta.selectionEnd = pos;
          ta.focus();
        }
      });
    },
    [hashPos, value, onChange],
  );

  const removeChip = useCallback(
    (step: string) => {
      if (disabled) return;
      const chipToken = `#${step}`;
      const idx = value.indexOf(chipToken);
      if (idx === -1) return;
      const newVal = value.slice(0, idx) + value.slice(idx + chipToken.length);
      onChange?.(newVal);
    },
    [disabled, value, onChange],
  );

  const handleBlur = useCallback(
    (e: React.FocusEvent) => {
      // Don't leave edit mode if clicking the dropdown
      if (dropdownRef.current?.contains(e.relatedTarget as Node)) return;
      setEditing(false);
      setShowDropdown(false);
    },
    [],
  );

  // Close dropdown on outside click
  useEffect(() => {
    if (!showDropdown) return;
    const handler = (e: MouseEvent) => {
      if (
        dropdownRef.current && !dropdownRef.current.contains(e.target as Node) &&
        textareaRef.current && !textareaRef.current.contains(e.target as Node)
      ) {
        setShowDropdown(false);
      }
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, [showDropdown]);

  // ── EDIT MODE: plain textarea + dropdown ──────────────────────────────
  if (editing && !disabled) {
    return (
      <div className="relative w-full">
        <textarea
          ref={textareaRef}
          value={value}
          onChange={handleChange}
          onKeyDown={handleKeyDown}
          onBlur={handleBlur}
          placeholder={placeholder}
          rows={1}
          className="w-full rounded-md border bg-background px-2.5 py-1.5 text-sm resize-none outline-none overflow-hidden transition-colors ring-1 ring-ring border-ring whitespace-pre-wrap break-words placeholder:text-muted-foreground"
          style={{ wordBreak: "break-word", minHeight: 36 }}
        />
        {showDropdown && filteredSteps.length > 0 && (
          <div
            ref={dropdownRef}
            className="absolute z-50 mt-1 left-0 min-w-[140px] max-h-48 overflow-auto rounded-md border bg-popover p-1 text-popover-foreground shadow-md"
          >
            {filteredSteps.map((s, i) => (
              <button
                key={i}
                type="button"
                onMouseDown={(e) => {
                  e.preventDefault();
                  insertStep(String(s.step));
                }}
                className="relative flex w-full cursor-pointer select-none items-center rounded-sm px-2 py-1.5 text-sm outline-none hover:bg-accent hover:text-accent-foreground"
              >
                Step {s.step}
              </button>
            ))}
          </div>
        )}
      </div>
    );
  }

  // ── DISPLAY MODE: rendered chips + text ───────────────────────────────
  return (
    <div
      onClick={() => {
        if (!disabled) setEditing(true);
      }}
      className={`min-h-[36px] w-full rounded-md border bg-background px-2.5 py-1.5 text-sm transition-colors whitespace-pre-wrap break-words
        ${disabled ? "opacity-50 cursor-not-allowed" : "cursor-text hover:border-ring"}`}
      style={{ wordBreak: "break-word" }}
    >
      {tokens.length > 0
        ? tokens.map((tok, i) => {
            if (tok.type === "chip") {
              return (
                <span
                  key={`c-${i}`}
                  className="inline-flex items-center gap-1 pl-2 pr-1 py-0.5 rounded-md bg-secondary text-secondary-foreground text-xs font-medium h-5 align-middle mx-0.5 select-none whitespace-nowrap"
                >
                  Step {tok.step}
                  {!disabled && (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        removeChip(tok.step);
                      }}
                      className="ml-0.5 rounded-full hover:bg-muted-foreground/20 p-0.5"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  )}
                </span>
              );
            }
            return <span key={`t-${i}`}>{tok.value}</span>;
          })
        : <span className="text-muted-foreground">{placeholder}</span>}
    </div>
  );
};

export default EditableStyledInput;