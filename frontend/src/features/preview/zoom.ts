export type Range = readonly [min: number, max: number];

/**
 * The x range that keeps the two values under the two fingers. `to` holds where the fingers are
 * now, as fractions of the range counted from its low end. Null when the fingers are too close
 * together, or have crossed, to say anything.
 */
export function pinchRange(values: Range, to: Range, data: Range): Range | null {
  const gap = to[1] - to[0];
  if (Math.abs(gap) < 0.05) {
    return null;
  }
  const full = data[1] - data[0];
  let span = (values[1] - values[0]) / gap;
  if (!(span > 0) || !Number.isFinite(span)) {
    return null;
  }
  span = Math.min(Math.max(span, full / 200), full);
  const min = Math.min(Math.max(values[0] - to[0] * span, data[0]), data[1] - span);
  return [min, min + span];
}
