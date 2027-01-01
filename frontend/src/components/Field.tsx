import { type InputHTMLAttributes, useId } from "react";
import type { UseFormRegisterReturn } from "react-hook-form";

interface FieldProps extends Omit<UseFormRegisterReturn, "ref"> {
  label: string;
  error?: string | undefined;
  multiline?: boolean | undefined;
  rows?: number | undefined;
  placeholder?: string | undefined;
  type?: "text" | "date" | "datetime-local" | undefined;
  inputMode?: InputHTMLAttributes<HTMLInputElement>["inputMode"] | undefined;
  dir?: "ltr" | "rtl" | "auto" | undefined;
  autoCapitalize?: InputHTMLAttributes<HTMLInputElement>["autoCapitalize"] | undefined;
  ref?: ((instance: HTMLInputElement | HTMLTextAreaElement | null) => void) | undefined;
}

export function Field({
  label,
  error,
  multiline = false,
  rows = 4,
  placeholder,
  type = "text",
  inputMode,
  dir,
  autoCapitalize,
  name,
  onChange,
  onBlur,
  ref,
  disabled,
  required,
  maxLength,
  minLength,
}: FieldProps) {
  const id = useId();
  const baseClass =
    "w-full rounded-xl bg-section-bg px-3 py-2.5 text-base text-text placeholder:text-hint outline-none ring-1 ring-secondary-bg focus:ring-accent";

  return (
    <div className="space-y-1.5 text-start">
      <label htmlFor={id} className="block text-sm font-medium text-section-header">
        {label}
      </label>
      {multiline ? (
        <textarea
          id={id}
          name={name}
          onChange={onChange}
          onBlur={onBlur}
          ref={ref}
          disabled={disabled}
          required={required}
          maxLength={maxLength}
          minLength={minLength}
          rows={rows}
          placeholder={placeholder}
          aria-invalid={Boolean(error)}
          className={baseClass}
        />
      ) : (
        <input
          id={id}
          type={type}
          inputMode={inputMode}
          dir={dir}
          autoCapitalize={autoCapitalize}
          name={name}
          onChange={onChange}
          onBlur={onBlur}
          ref={ref}
          disabled={disabled}
          required={required}
          maxLength={maxLength}
          minLength={minLength}
          placeholder={placeholder}
          aria-invalid={Boolean(error)}
          className={baseClass}
        />
      )}
      {error ? (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  );
}
