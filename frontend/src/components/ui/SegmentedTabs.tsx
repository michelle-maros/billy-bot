"use client";

// The pill-shaped tab bar used inside a page (Presupuestos now; the other
// pages still carry their own copy and move here in phases 4 and 5).
export function SegmentedTabs<T extends string>({
  tabs,
  value,
  onChange,
}: {
  tabs: { id: T; label: string }[];
  value: T;
  onChange: (id: T) => void;
}) {
  return (
    <div role="tablist" className="flex gap-1 rounded-lg bg-gray-100 p-1 text-xs font-medium">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          type="button"
          role="tab"
          aria-selected={value === tab.id}
          onClick={() => onChange(tab.id)}
          className={`flex-1 rounded-md px-2 ${
            value === tab.id ? "bg-white text-gray-900 shadow-sm" : "text-gray-500"
          }`}
        >
          {tab.label}
        </button>
      ))}
    </div>
  );
}
