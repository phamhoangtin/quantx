import {
  EM_DASH,
  formatBool,
  formatInt,
  formatLargeValue,
  formatNumber,
  formatPercent,
  formatPercentPlain,
  formatPriceVN,
} from "@/lib/format";

/**
 * Indicator group/column config for the stock detail screen — front_end.md
 * §4.2/§4.5. Mirrors `app/storage/repositories/indicator_repo.py`'s column
 * groups (TREND/MOMENTUM/VOLATILITY/VOLUME/RETURN+RS/RISK+DIVIDEND — the
 * last two backend groups are merged into "Rủi ro & chất lượng" here since
 * dividend is only 3 columns and only meaningful for the VN `income`
 * variant). This is presentation config (labels, which formatter to use) —
 * not scoring, not a threshold decision.
 */

export type IndicatorFormat =
  | "price"
  | "large"
  | "number1"
  | "number2"
  | "percent"
  | "percentPlain"
  | "int"
  | "bool";

export interface IndicatorFieldConfig {
  key: string;
  label: string;
  format: IndicatorFormat;
  /** Attach the cross-sectional percentile from `percentiles[key]` (§4.5). */
  hasPercentile?: boolean;
}

export interface IndicatorGroupConfig {
  key: string;
  title: string;
  /** Which field's formatted value is shown in the collapsed header. */
  representativeKey: string;
  fields: IndicatorFieldConfig[];
}

export const INDICATOR_GROUPS: IndicatorGroupConfig[] = [
  {
    key: "trend",
    title: "Xu hướng",
    representativeKey: "adx_14",
    fields: [
      { key: "ema_20", label: "EMA 20", format: "price" },
      { key: "ema_50", label: "EMA 50", format: "price" },
      { key: "ema_200", label: "EMA 200", format: "price" },
      { key: "sma_50", label: "SMA 50", format: "price" },
      { key: "sma_200", label: "SMA 200", format: "price" },
      { key: "adx_14", label: "ADX 14", format: "number1" },
      { key: "ema20_above_ema50", label: "EMA20 > EMA50", format: "bool" },
      { key: "ema50_above_ema200", label: "EMA50 > EMA200", format: "bool" },
      { key: "trend_alignment_flag", label: "Trend alignment", format: "bool" },
    ],
  },
  {
    key: "momentum",
    title: "Động lượng",
    representativeKey: "rsi_14",
    fields: [
      { key: "rsi_14", label: "RSI 14", format: "number1" },
      { key: "macd_line", label: "MACD line", format: "number2" },
      { key: "macd_signal", label: "MACD signal", format: "number2" },
      { key: "macd_hist", label: "MACD hist", format: "number2" },
      { key: "macd_hist_cross_positive", label: "Hist cross (event)", format: "bool" },
      { key: "macd_bullish_cross", label: "MACD bullish cross", format: "bool" },
      { key: "stoch_k", label: "Stoch %K", format: "number1" },
      { key: "stoch_d", label: "Stoch %D", format: "number1" },
      { key: "stoch_oversold_cross", label: "Stoch oversold cross", format: "bool" },
      { key: "cci_20", label: "CCI 20", format: "number1" },
    ],
  },
  {
    key: "volatility",
    title: "Biến động",
    representativeKey: "volatility_60d",
    fields: [
      { key: "bb_upper", label: "Bollinger upper", format: "price" },
      { key: "bb_middle", label: "Bollinger middle", format: "price" },
      { key: "bb_lower", label: "Bollinger lower", format: "price" },
      { key: "bb_pct_b", label: "BB %B", format: "number2" },
      { key: "bb_width", label: "BB width", format: "number2" },
      { key: "atr_14", label: "ATR 14", format: "price" },
      { key: "atr_pct", label: "ATR %", format: "percentPlain" },
      { key: "volatility_20d", label: "Volatility 20d", format: "percentPlain" },
      {
        key: "volatility_60d",
        label: "Volatility 60d",
        format: "percentPlain",
        hasPercentile: true,
      },
      { key: "ann_volatility_20d", label: "Ann. volatility 20d", format: "percentPlain" },
    ],
  },
  {
    key: "volume",
    title: "Khối lượng",
    representativeKey: "avg_value_20d",
    fields: [
      { key: "obv", label: "OBV", format: "large" },
      { key: "vwap_20d", label: "VWAP 20d", format: "price" },
      { key: "mfi_14", label: "MFI 14", format: "number1" },
      { key: "avg_volume_20d", label: "Avg volume 20d", format: "large" },
      { key: "avg_volume_60d", label: "Avg volume 60d", format: "large" },
      {
        key: "avg_value_20d",
        label: "Avg value 20d",
        format: "large",
        hasPercentile: true,
      },
      { key: "avg_value_60d", label: "Avg value 60d", format: "large" },
      { key: "volume_ratio_20d", label: "Volume ratio 20d", format: "number2" },
    ],
  },
  {
    key: "returns_rs",
    title: "Sức mạnh tương đối",
    representativeKey: "rs_score_6m",
    fields: [
      { key: "return_1w", label: "Return 1w", format: "percent" },
      { key: "return_1m", label: "Return 1m", format: "percent" },
      { key: "return_3m", label: "Return 3m", format: "percent" },
      { key: "return_6m", label: "Return 6m", format: "percent" },
      { key: "return_1y", label: "Return 1y", format: "percent" },
      { key: "rs_score_3m", label: "RS score 3m", format: "percent" },
      { key: "rs_score_6m", label: "RS score 6m", format: "percent" },
      { key: "rs_rank_3m", label: "RS rank 3m", format: "int" },
      { key: "rs_rank_6m", label: "RS rank 6m", format: "int" },
    ],
  },
  {
    key: "risk",
    title: "Rủi ro & chất lượng",
    representativeKey: "current_drawdown",
    fields: [
      { key: "rolling_high_252d", label: "52w high", format: "price" },
      { key: "rolling_low_252d", label: "52w low", format: "price" },
      {
        key: "distance_52w_high",
        label: "Distance 52w high",
        format: "percent",
        hasPercentile: true,
      },
      { key: "distance_52w_low", label: "Distance 52w low", format: "percent" },
      {
        key: "current_drawdown",
        label: "Current drawdown",
        format: "percent",
        hasPercentile: true,
      },
      { key: "max_drawdown_252d", label: "Max drawdown 252d", format: "percent" },
      { key: "gap_pct", label: "Gap %", format: "percent" },
      { key: "abnormal_return_flag", label: "Abnormal return", format: "bool" },
      { key: "abnormal_volume_flag", label: "Abnormal volume", format: "bool" },
      { key: "data_quality_flag", label: "Data quality flag", format: "bool" },
      { key: "dividend_yield", label: "Dividend yield", format: "percentPlain" },
      { key: "yield_vs_rfr", label: "Yield vs risk-free", format: "percent" },
      { key: "yield_above_rfr_flag", label: "Yield > RFR", format: "bool" },
    ],
  },
];

function toNumber(value: unknown): number | null {
  if (typeof value === "number") return Number.isNaN(value) ? null : value;
  if (typeof value === "string" && value.trim() !== "") {
    const n = Number(value);
    return Number.isNaN(n) ? null : n;
  }
  return null;
}

function toBool(value: unknown): boolean | null {
  return typeof value === "boolean" ? value : null;
}

/** Dispatches a raw `indicators[key]` value (`unknown`, JSON pass-through) to the right formatter. */
export function formatIndicatorValue(format: IndicatorFormat, raw: unknown): string {
  switch (format) {
    case "price":
      return formatPriceVN(toNumber(raw));
    case "large":
      return formatLargeValue(toNumber(raw));
    case "number1":
      return formatNumber(toNumber(raw), { decimals: 1 });
    case "number2":
      return formatNumber(toNumber(raw), { decimals: 2 });
    case "percent":
      return formatPercent(toNumber(raw));
    case "percentPlain":
      return formatPercentPlain(toNumber(raw));
    case "int":
      return formatInt(toNumber(raw));
    case "bool":
      return formatBool(toBool(raw));
    default:
      return EM_DASH;
  }
}
