import type { LucideIcon } from "lucide-react";
import {
  Sunrise,
  LineChart,
  Eye,
  Wallet,
  FlaskConical,
  MessageCircleQuestion,
  Settings,
  GraduationCap,
} from "lucide-react";

export type NavItem = {
  href: string;
  label: string;
  icon: LucideIcon;
  /** Pathname prefix used to compute the active state (supports dynamic routes). */
  matchPrefix: string;
};

/**
 * The routes — front_end.md §3 order, plus `/learning` (added 2026-10-19).
 * `/stock/[ticker]` is a dynamic route; the sidebar links to a concrete
 * placeholder ticker (FPT) since there is no "current ticker" outside of
 * that route itself.
 */
export const NAV_ITEMS: NavItem[] = [
  { href: "/", label: "Hôm nay", icon: Sunrise, matchPrefix: "/" },
  {
    href: "/stock/FPT",
    label: "Chi tiết mã",
    icon: LineChart,
    matchPrefix: "/stock",
  },
  { href: "/watchlist", label: "Theo dõi", icon: Eye, matchPrefix: "/watchlist" },
  { href: "/portfolio", label: "Danh mục", icon: Wallet, matchPrefix: "/portfolio" },
  {
    href: "/backtest",
    label: "Backtest",
    icon: FlaskConical,
    matchPrefix: "/backtest",
  },
  {
    href: "/ask",
    label: "Hỏi đáp",
    icon: MessageCircleQuestion,
    matchPrefix: "/ask",
  },
  {
    href: "/learning",
    label: "Học chỉ số",
    icon: GraduationCap,
    matchPrefix: "/learning",
  },
  { href: "/settings", label: "Cài đặt", icon: Settings, matchPrefix: "/settings" },
];

export function isNavItemActive(pathname: string, item: NavItem): boolean {
  if (item.matchPrefix === "/") {
    return pathname === "/";
  }
  return pathname === item.matchPrefix || pathname.startsWith(`${item.matchPrefix}/`);
}
