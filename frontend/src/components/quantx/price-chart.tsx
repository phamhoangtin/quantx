"use client";

import * as React from "react";
import { useTheme } from "next-themes";
import {
  CandlestickSeries,
  ColorType,
  HistogramSeries,
  createChart,
  type IChartApi,
} from "lightweight-charts";

import type { PriceBar } from "@/lib/api/types";

const LIGHT_PALETTE = {
  text: "#52525b",
  grid: "#e4e4e7",
  up: "#16a34a",
  down: "#dc2626",
  volume: "#a1a1aa",
};
const DARK_PALETTE = {
  text: "#a1a1aa",
  grid: "#27272a",
  up: "#4ade80",
  down: "#f87171",
  volume: "#71717a",
};

type ChartableBar = PriceBar & { open: number; high: number; low: number; close: number };

function isChartable(bar: PriceBar): bar is ChartableBar {
  return bar.open !== null && bar.high !== null && bar.low !== null && bar.close !== null;
}

/**
 * Candlestick + volume chart — `'use client'` kept to just this leaf; data
 * is fetched server-side and passed in as props (front_end.md §0.4). Uses
 * `close`/`open`/`high`/`low` RAW from `/prices` — never `adj_close`
 * (AGENTS.md: raw OHLC for display, adjusted for indicators only).
 */
export function PriceChart({ bars }: { bars: PriceBar[] }) {
  const containerRef = React.useRef<HTMLDivElement>(null);
  const { resolvedTheme } = useTheme();
  const [mounted, setMounted] = React.useState(false);

  React.useEffect(() => setMounted(true), []);

  const chartableBars = React.useMemo(() => bars.filter(isChartable), [bars]);

  React.useEffect(() => {
    const container = containerRef.current;
    if (!container || chartableBars.length === 0) return;

    const palette = resolvedTheme === "dark" ? DARK_PALETTE : LIGHT_PALETTE;
    const reducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let chart: IChartApi | null = createChart(container, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: palette.text,
      },
      grid: {
        vertLines: { color: palette.grid },
        horzLines: { color: palette.grid },
      },
      timeScale: { borderColor: palette.grid },
      rightPriceScale: { borderColor: palette.grid },
      kineticScroll: { touch: !reducedMotion, mouse: false },
    });

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: palette.up,
      downColor: palette.down,
      borderVisible: false,
      wickUpColor: palette.up,
      wickDownColor: palette.down,
    });
    candleSeries.setData(
      chartableBars.map((b) => ({
        time: b.trade_date,
        open: b.open,
        high: b.high,
        low: b.low,
        close: b.close,
      }))
    );

    const volumeBars = chartableBars.filter(
      (b): b is ChartableBar & { volume: number } => b.volume !== null
    );
    if (volumeBars.length > 0) {
      const volumeSeries = chart.addSeries(HistogramSeries, {
        color: palette.volume,
        priceFormat: { type: "volume" },
        priceScaleId: "",
      });
      volumeSeries.priceScale().applyOptions({
        scaleMargins: { top: 0.82, bottom: 0 },
      });
      volumeSeries.setData(
        volumeBars.map((b) => ({ time: b.trade_date, value: b.volume }))
      );
    }

    chart.timeScale().fitContent();

    return () => {
      chart?.remove();
      chart = null;
    };
  }, [chartableBars, resolvedTheme]);

  if (!mounted) {
    return (
      <div className="h-[360px] w-full rounded-lg border border-border bg-muted/20" />
    );
  }

  if (chartableBars.length === 0) {
    return (
      <div className="flex h-[360px] w-full items-center justify-center rounded-lg border border-border text-sm text-muted-foreground">
        Không có dữ liệu giá để vẽ biểu đồ
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      className="h-[360px] w-full rounded-lg border border-border"
    />
  );
}
