import fs from "node:fs";
import path from "node:path";

/**
 * Static glossary reader — front_end.md §4.1 tầng 1. Reads
 * `docs/indicators/<key>.md` from disk server-side, NEVER calls an LLM.
 * Server-only module (uses `node:fs`) — import it only from Server
 * Components / other server-only modules, never from a `'use client'` file.
 * Results are cached in-memory per server process (10 tiny files, ~50 more
 * to come — not worth a build-time bundling step for this).
 */

export interface GlossaryEntry {
  title: string;
  body: string;
  source: string;
}

// `frontend/` is the Next.js project root (cwd when running `next dev`/`next
// build`); `docs/indicators/` lives one level up, at the repo root.
const GLOSSARY_DIR = path.join(process.cwd(), "..", "docs", "indicators");

const cache = new Map<string, GlossaryEntry | null>();

export function getGlossaryEntry(key: string): GlossaryEntry | null {
  if (cache.has(key)) {
    return cache.get(key) ?? null;
  }

  let entry: GlossaryEntry | null = null;
  try {
    const filePath = path.join(GLOSSARY_DIR, `${key}.md`);
    const raw = fs.readFileSync(filePath, "utf-8");
    const titleLine = raw.split("\n").find((line) => line.startsWith("# "));
    const title = titleLine ? titleLine.replace(/^#\s+/, "").trim() : key;
    const body = raw.replace(/^#[^\n]*\n+/, "").trim();
    entry = { title, body, source: `docs/indicators/${key}.md` };
  } catch {
    entry = null;
  }

  cache.set(key, entry);
  return entry;
}
