import { haptic } from "../telegram/haptics";

export interface SegmentedOption<T extends string> {
  value: T;
  label: string;
}

interface SegmentedProps<T extends string> {
  label: string;
  options: ReadonlyArray<SegmentedOption<T>>;
  value: T;
  onChange: (value: T) => void;
}

export function Segmented<T extends string>({
  label,
  options,
  value,
  onChange,
}: SegmentedProps<T>) {
  return (
    <fieldset className="space-y-1.5 text-start">
      <legend className="block text-sm font-medium text-section-header">{label}</legend>
      <div className="flex gap-2 overflow-x-auto pb-1">
        {options.map((option) => {
          const active = value === option.value;
          return (
            <button
              key={option.value}
              type="button"
              aria-pressed={active}
              onClick={() => {
                if (value !== option.value) {
                  haptic.tap();
                  onChange(option.value);
                }
              }}
              className={`shrink-0 rounded-full px-3.5 py-1.5 text-sm font-medium transition-opacity active:opacity-70 ${
                active ? "bg-button text-button-text" : "bg-secondary-bg text-text"
              }`}
            >
              {option.label}
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}
