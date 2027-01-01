import { type ReactNode, useId } from "react";
import type { UseFormRegisterReturn } from "react-hook-form";

interface SelectFieldProps extends Omit<UseFormRegisterReturn, "ref"> {
  label: string;
  error?: string | undefined;
  children: ReactNode;
  ref?: ((instance: HTMLSelectElement | null) => void) | undefined;
}

export function SelectField({
  label,
  error,
  children,
  name,
  onChange,
  onBlur,
  ref,
  disabled,
  required,
}: SelectFieldProps) {
  const id = useId();

  return (
    <div className="space-y-1.5 text-start">
      <label htmlFor={id} className="block text-sm font-medium text-section-header">
        {label}
      </label>
      <div className="relative">
        <select
          id={id}
          name={name}
          onChange={onChange}
          onBlur={onBlur}
          ref={ref}
          disabled={disabled}
          required={required}
          aria-invalid={Boolean(error)}
          className="w-full appearance-none rounded-xl bg-section-bg py-2.5 ps-3 pe-9 text-base text-text outline-none ring-1 ring-secondary-bg focus:ring-accent"
        >
          {children}
        </select>
        <svg
          aria-hidden="true"
          viewBox="0 0 20 20"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          className="pointer-events-none absolute end-3 top-1/2 size-4 -translate-y-1/2 text-hint"
        >
          <path d="M5 8l5 5 5-5" />
        </svg>
      </div>
      {error ? (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  );
}
