"use client";

import { useEffect, useRef, useState } from "react";

// Values are numbers (account ids) or strings (months), never mixed in one list.
type Option<T> = { value: T; label: string };

type Props<T> = {
  options: Option<T>[];
  selected: T[];
  onChange: (next: T[]) => void;
  label: string;
  allLabel: string;
  nSelectedLabel: (n: number) => string;
};

export function MultiSelectDropdown<T extends number | string>({
  options,
  selected,
  onChange,
  label,
  allLabel,
  nSelectedLabel,
}: Props<T>) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    function onClickOutside(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, [open]);

  function toggle(value: T) {
    onChange(selected.includes(value) ? selected.filter((v) => v !== value) : [...selected, value]);
  }

  const summary =
    selected.length === 0
      ? allLabel
      : selected.length === 1
        ? (options.find((o) => o.value === selected[0])?.label ?? allLabel)
        : nSelectedLabel(selected.length);

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center justify-between rounded-md border border-gray-300 bg-white px-2 py-1.5 text-left"
      >
        <span className="truncate">
          {label}: {summary}
        </span>
        <span className="ml-1 shrink-0 text-gray-500">▾</span>
      </button>
      {open && (
        <div className="absolute z-10 mt-1 max-h-64 w-full overflow-y-auto rounded-md border border-gray-300 bg-white shadow-lg">
          <label className="flex items-center gap-2 border-b border-gray-100 px-2 py-1.5 text-sm">
            <input type="checkbox" checked={selected.length === 0} onChange={() => onChange([])} />
            {allLabel}
          </label>
          {options.map((opt) => (
            <label key={opt.value} className="flex items-center gap-2 px-2 py-1.5 text-sm">
              <input
                type="checkbox"
                checked={selected.includes(opt.value)}
                onChange={() => toggle(opt.value)}
              />
              <span className="truncate">{opt.label}</span>
            </label>
          ))}
        </div>
      )}
    </div>
  );
}
