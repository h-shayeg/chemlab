const PERSIAN_ZERO = 0x06f0;
const ARABIC_ZERO = 0x0660;

export function parseNumber(text: string): number | null {
  const trimmed = text.trim();
  if (trimmed === "") {
    return null;
  }
  const normalized = trimmed
    .replace(/[۰-۹]/g, (ch) => String(ch.charCodeAt(0) - PERSIAN_ZERO))
    .replace(/[٠-٩]/g, (ch) => String(ch.charCodeAt(0) - ARABIC_ZERO))
    .replace(/[٫,]/g, ".");
  return Number(normalized);
}
