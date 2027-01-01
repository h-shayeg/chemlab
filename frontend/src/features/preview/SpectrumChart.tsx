import { useEffect, useRef, useState } from "react";
import uPlot from "uplot";
import "uplot/dist/uPlot.min.css";
import type { Spectrum } from "../../api/types";
import { fa } from "../../i18n/fa";
import { pinchRange, type Range } from "./zoom";

const HEIGHT = 240;
const FONT = "11px system-ui, sans-serif";

function themeColor(name: string, fallback: string): string {
  const value = getComputedStyle(document.documentElement).getPropertyValue(name);
  return value.trim() || fallback;
}

const lineColor = () => themeColor("--tg-theme-accent-text-color", "#2481cc");
const textColor = () => themeColor("--tg-theme-hint-color", "#808080");
const gridColor = () => "rgba(128, 128, 128, 0.18)";

const compact = new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 2 });

/** Latin digits, as on the instrument's own plots. */
export function formatValue(value: number): string {
  return Math.abs(value) >= 10_000 ? compact.format(value) : String(Number(value.toPrecision(6)));
}

function options(data: Spectrum, width: number): uPlot.Options {
  const axis: uPlot.Axis = {
    stroke: textColor,
    font: FONT,
    labelFont: FONT,
    grid: { stroke: gridColor, width: 1 },
    ticks: { stroke: gridColor, width: 1 },
    values: (_u, ticks) => ticks.map(formatValue),
  };
  return {
    width,
    height: HEIGHT,
    legend: { show: false },
    cursor: { y: false },
    scales: { x: { time: false, dir: data.x_reversed ? -1 : 1 } },
    axes: [
      { ...axis, label: data.x_label, labelSize: 18, size: 30 },
      { ...axis, size: 48, ...(data.y_label ? { label: data.y_label, labelSize: 18 } : {}) },
    ],
    series: [{}, { stroke: lineColor, width: 1.5, points: { show: false } }],
  };
}

/** One finger reads values, two fingers zoom and move. uPlot itself only knows the mouse. */
function addTouch(plot: uPlot, x: readonly number[]): () => void {
  const over = plot.over;
  const fingers = new Map<number, number>();
  let held: Range | null = null;
  const bounds: Range = [x[0] ?? 0, x[x.length - 1] ?? 0];

  const leftOf = (event: PointerEvent) => event.clientX - over.getBoundingClientRect().left;
  const pair = (): Range | null => {
    const [a, b] = [...fingers.values()];
    return a === undefined || b === undefined ? null : [a, b];
  };
  const read = (event: PointerEvent) => {
    plot.setCursor({ left: leftOf(event), top: event.clientY - over.getBoundingClientRect().top });
  };

  function down(event: PointerEvent) {
    if (event.pointerType === "mouse") {
      return;
    }
    fingers.set(event.pointerId, leftOf(event));
    const at = pair();
    if (at) {
      held = [plot.posToVal(at[0], "x"), plot.posToVal(at[1], "x")];
    } else {
      read(event);
    }
  }

  function move(event: PointerEvent) {
    if (!fingers.has(event.pointerId)) {
      return;
    }
    fingers.set(event.pointerId, leftOf(event));
    const at = pair();
    const { min, max } = plot.scales.x ?? {};
    if (!at) {
      read(event);
    } else if (held && min != null && max != null) {
      const width = over.getBoundingClientRect().width;
      // Reversed scales count from the right edge.
      const fraction = (left: number) =>
        plot.scales.x?.dir === -1 ? 1 - left / width : left / width;
      const range = pinchRange(held, [fraction(at[0]), fraction(at[1])], bounds);
      if (range) {
        plot.setScale("x", { min: range[0], max: range[1] });
      }
    }
  }

  function up(event: PointerEvent) {
    fingers.delete(event.pointerId);
    held = null;
  }

  over.addEventListener("pointerdown", down);
  over.addEventListener("pointermove", move);
  over.addEventListener("pointerup", up);
  over.addEventListener("pointercancel", up);
  // A vertical swipe still scrolls the page.
  over.style.touchAction = "pan-y";
  return () => {
    over.removeEventListener("pointerdown", down);
    over.removeEventListener("pointermove", move);
    over.removeEventListener("pointerup", up);
    over.removeEventListener("pointercancel", up);
  };
}

export function SpectrumChart({ data, name }: { data: Spectrum; name: string }) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useRef<uPlot | null>(null);
  const [at, setAt] = useState<number | null>(null);
  const [zoomed, setZoomed] = useState(false);

  useEffect(() => {
    const element = host.current;
    if (!element) {
      return;
    }
    const first = data.x[0] ?? 0;
    const last = data.x[data.x.length - 1] ?? 0;
    const plot = new uPlot(
      {
        ...options(data, element.clientWidth || 320),
        hooks: {
          setCursor: [(u) => setAt(u.cursor.idx ?? null)],
          setScale: [
            (u, key) => {
              const { min, max } = u.scales.x ?? {};
              if (key === "x" && min != null && max != null) {
                setZoomed(min > first || max < last);
              }
            },
          ],
        },
      },
      [data.x, data.y],
      element,
    );
    chart.current = plot;
    const removeTouch = addTouch(plot, data.x);

    const resize = new ResizeObserver(() => {
      if (element.clientWidth > 0 && element.clientWidth !== plot.width) {
        plot.setSize({ width: element.clientWidth, height: HEIGHT });
      }
    });
    resize.observe(element);
    // The canvas does not follow the theme by itself.
    const theme = new MutationObserver(() => plot.redraw(false));
    theme.observe(document.documentElement, { attributes: true });

    return () => {
      theme.disconnect();
      resize.disconnect();
      removeTouch();
      plot.destroy();
      chart.current = null;
    };
  }, [data]);

  const x = at === null ? undefined : data.x[at];
  const y = at === null ? undefined : data.y[at];

  function reset() {
    chart.current?.setScale("x", { min: data.x[0] ?? 0, max: data.x[data.x.length - 1] ?? 0 });
  }

  return (
    <div className="space-y-1">
      <div className="flex min-h-7 items-center justify-between gap-3">
        {x === undefined || y === undefined ? (
          <p className="text-xs text-hint">{fa.preview.hint}</p>
        ) : (
          <p dir="ltr" className="text-sm font-medium tabular-nums text-text">
            {formatValue(x)} , {formatValue(y)}
          </p>
        )}
        {zoomed ? (
          <button
            type="button"
            onClick={reset}
            className="shrink-0 rounded-lg py-1 text-sm font-medium text-accent active:opacity-70"
          >
            {fa.preview.reset}
          </button>
        ) : null}
      </div>
      <div ref={host} dir="ltr" role="img" aria-label={fa.preview.label(name)} />
    </div>
  );
}
