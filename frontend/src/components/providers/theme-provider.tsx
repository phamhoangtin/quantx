"use client";

import * as React from "react";
import { ThemeProvider as NextThemesProvider } from "next-themes";
import type { ThemeProviderProps } from "next-themes";

/**
 * Dark mode wrapper (next-themes). Defaults to OS setting (`defaultTheme="system"`),
 * toggles the `.dark` class on <html> (matches shadcn's `@custom-variant dark` in
 * globals.css). `suppressHydrationWarning` on <html> in the root layout avoids a
 * flash of wrong theme on first paint.
 */
export function ThemeProvider({ children, ...props }: ThemeProviderProps) {
  return <NextThemesProvider {...props}>{children}</NextThemesProvider>;
}
