"use client";

import {
  KeyboardEvent,
  MouseEvent,
  useEffect,
  useId,
  useRef,
  useState,
} from "react";

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

interface SelectProps {
  value: string;
  onChange: (value: string) => void;
  options: SelectOption[];
  placeholder?: string;
  disabled?: boolean;
  id?: string;
  className?: string;
}

export function Select({
  value,
  onChange,
  options,
  placeholder = "Pilih...",
  disabled = false,
  id,
  className,
}: SelectProps) {
  const [open, setOpen] = useState(false);
  const [focusedIndex, setFocusedIndex] = useState(-1);
  const [opensAbove, setOpensAbove] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const uid = useId();
  const triggerId = id ?? `sel-trigger-${uid}`;
  const listId = `sel-list-${uid}`;

  const selected = options.find((o) => o.value === value);
  const label = selected ? selected.label : placeholder;
  const isPlaceholder = !selected;

  function openDropdown() {
    if (disabled) return;
    const trigger = triggerRef.current?.getBoundingClientRect();
    if (trigger) {
      setOpensAbove(window.innerHeight - trigger.bottom < Math.min(288, trigger.top));
    }
    setOpen(true);
    const selectedIndex = options.findIndex((o) => o.value === value && !o.disabled);
    const firstEnabledIndex = options.findIndex((o) => !o.disabled);
    setFocusedIndex(selectedIndex >= 0 ? selectedIndex : firstEnabledIndex);
  }

  function closeDropdown() {
    setOpen(false);
    setFocusedIndex(-1);
    triggerRef.current?.focus();
  }

  function choose(opt: SelectOption, e?: MouseEvent) {
    e?.preventDefault();
    if (opt.disabled) return;
    onChange(opt.value);
    closeDropdown();
  }

  function handleTriggerKey(e: KeyboardEvent<HTMLButtonElement>) {
    if (disabled) return;
    if (e.key === "Enter" || e.key === " " || e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      openDropdown();
    }
  }

  function handleListKey(e: KeyboardEvent<HTMLUListElement>) {
    const enabledIndexes = options
      .map((o, i) => (!o.disabled ? i : -1))
      .filter((i) => i >= 0);

    if (e.key === "Escape") {
      e.preventDefault();
      closeDropdown();
      return;
    }

    if (e.key === "ArrowDown") {
      e.preventDefault();
      const next = enabledIndexes.find((i) => i > focusedIndex);
      if (next !== undefined) setFocusedIndex(next);
      return;
    }

    if (e.key === "ArrowUp") {
      e.preventDefault();
      const prev = [...enabledIndexes].reverse().find((i) => i < focusedIndex);
      if (prev !== undefined) setFocusedIndex(prev);
      return;
    }

    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      if (focusedIndex >= 0 && focusedIndex < options.length) {
        const opt = options[focusedIndex];
        if (!opt.disabled) choose(opt);
      }
      return;
    }

    if (e.key === "Tab") {
      closeDropdown();
    }
  }

  useEffect(() => {
    if (!open) return;
    function onPointerDown(e: PointerEvent) {
      if (
        !triggerRef.current?.contains(e.target as Node) &&
        !listRef.current?.contains(e.target as Node)
      ) {
        closeDropdown();
      }
    }
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  });

  useEffect(() => {
    if (!open) return;
    if (listRef.current) {
      listRef.current.focus();
    }
  }, [open]);

  useEffect(() => {
    if (!open || focusedIndex < 0 || !listRef.current) return;
    const item = listRef.current.querySelectorAll<HTMLLIElement>("[role=option]")[focusedIndex];
    item?.scrollIntoView({ block: "nearest" });
  }, [focusedIndex, open]);

  return (
    <div
      className={`virSelect${className ? ` ${className}` : ""}`}
      style={{ position: "relative", display: "inline-block", width: "100%" }}
    >
      <button
        ref={triggerRef}
        id={triggerId}
        type="button"
        role="combobox"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={listId}
        aria-disabled={disabled}
        disabled={disabled}
        onClick={open ? closeDropdown : openDropdown}
        onKeyDown={handleTriggerKey}
        className="virSelectTrigger"
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "0.5rem",
          width: "100%",
          height: "2.25rem",
          padding: "0 0.625rem",
          border: "1px solid var(--input)",
          borderRadius: "var(--radius-md)",
          background: "transparent",
          color: isPlaceholder ? "var(--muted-foreground)" : "var(--foreground)",
          fontSize: "0.875rem",
          fontFamily: "inherit",
          cursor: disabled ? "not-allowed" : "pointer",
          opacity: disabled ? 0.5 : 1,
          boxShadow: "var(--shadow-xs)",
          transition: "border-color 120ms ease, box-shadow 120ms ease",
          outline: "none",
          textAlign: "left",
          whiteSpace: "nowrap",
          overflow: "hidden",
        }}
      >
        <span
          style={{
            flex: 1,
            minWidth: 0,
            overflow: "hidden",
            textOverflow: "ellipsis",
            whiteSpace: "nowrap",
          }}
        >
          {label}
        </span>
        <ChevronIcon open={open} />
      </button>

      {open && (
        <ul
          ref={listRef}
          id={listId}
          role="listbox"
          aria-labelledby={triggerId}
          tabIndex={0}
          onKeyDown={handleListKey}
          style={{
            position: "absolute",
            top: opensAbove ? "auto" : "calc(100% + 4px)",
            bottom: opensAbove ? "calc(100% + 4px)" : "auto",
            left: 0,
            zIndex: 60,
            minWidth: "100%",
            maxHeight: "18rem",
            overflowY: "auto",
            overflowX: "hidden",
            margin: 0,
            padding: "0.25rem",
            listStyle: "none",
            border: "1px solid var(--border)",
            borderRadius: "var(--radius-lg)",
            background: "var(--popover)",
            color: "var(--popover-foreground)",
            boxShadow: "var(--shadow-md)",
            outline: "none",
          }}
        >
          {options.map((opt, i) => {
            const isSelected = opt.value === value;
            const isFocused = i === focusedIndex;
            return (
              <li
                key={opt.value}
                role="option"
                aria-selected={isSelected}
                aria-disabled={opt.disabled}
                onMouseDown={(e) => choose(opt, e)}
                onMouseEnter={() => !opt.disabled && setFocusedIndex(i)}
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: "0.5rem",
                  height: "2rem",
                  padding: "0 0.5rem",
                  borderRadius: "var(--radius-md)",
                  fontSize: "0.875rem",
                  cursor: opt.disabled ? "not-allowed" : "pointer",
                  opacity: opt.disabled ? 0.5 : 1,
                  background: isFocused
                    ? "var(--accent)"
                    : "transparent",
                  color: isFocused
                    ? "var(--accent-foreground)"
                    : "var(--popover-foreground)",
                  fontWeight: isSelected ? 500 : 400,
                  userSelect: "none",
                  transition: "background 80ms ease",
                }}
              >
                <span
                  style={{
                    flex: 1,
                    minWidth: 0,
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                    whiteSpace: "nowrap",
                  }}
                >
                  {opt.label}
                </span>
                {isSelected && (
                  <CheckIcon />
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

function ChevronIcon({ open }: { open: boolean }) {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      style={{
        flexShrink: 0,
        color: "var(--muted-foreground)",
        transform: open ? "rotate(180deg)" : "rotate(0deg)",
        transition: "transform 150ms ease",
        pointerEvents: "none",
      }}
      aria-hidden="true"
    >
      <polyline points="6 9 12 15 18 9" />
    </svg>
  );
}

function CheckIcon() {
  return (
    <svg
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      style={{
        flexShrink: 0,
        color: "var(--foreground)",
        pointerEvents: "none",
      }}
      aria-hidden="true"
    >
      <polyline points="20 6 9 17 4 12" />
    </svg>
  );
}
