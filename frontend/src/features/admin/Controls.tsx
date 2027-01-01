import { useId } from "react";

interface NumberInputProps {
  label: string;
  value: string;
  onChange: (value: string) => void;
  error?: string | undefined;
  hint?: string | undefined;
  placeholder?: string | undefined;
}

export function NumberInput({
  label,
  value,
  onChange,
  error,
  hint,
  placeholder,
}: NumberInputProps) {
  const id = useId();
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-sm font-medium text-section-header">
        {label}
      </label>
      <input
        id={id}
        inputMode="numeric"
        dir="ltr"
        value={value}
        placeholder={placeholder}
        onChange={(event) => onChange(event.target.value)}
        aria-invalid={Boolean(error)}
        className="w-full rounded-xl bg-section-bg px-3 py-2.5 text-end text-base text-text outline-none ring-1 ring-secondary-bg placeholder:text-hint focus:ring-accent"
      />
      {error ? (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      ) : hint ? (
        <p className="text-xs text-hint">{hint}</p>
      ) : null}
    </div>
  );
}

interface ToggleProps {
  label: string;
  pressed: boolean;
  onChange: (pressed: boolean) => void;
}

export function Toggle({ label, pressed, onChange }: ToggleProps) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      onClick={() => onChange(!pressed)}
      className="flex w-full items-center justify-between gap-3 rounded-xl bg-section-bg px-3 py-3 text-start text-sm text-text active:opacity-70"
    >
      <span>{label}</span>
      <span
        aria-hidden
        className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-md text-sm ring-1 ${
          pressed ? "bg-button text-button-text ring-button" : "ring-hint"
        }`}
      >
        {pressed ? "✓" : ""}
      </span>
    </button>
  );
}
