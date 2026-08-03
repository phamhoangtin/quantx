import { Badge } from "@/components/ui/badge";
import { EM_DASH } from "@/lib/format";
import { isKnownBucket } from "@/lib/portfolio/bucket";

/**
 * `core` | `sleeve` label. Takes `bucket: string` (not `Bucket`) on purpose —
 * this is the defensive boundary: it re-checks the value with
 * `isKnownBucket` instead of trusting the caller's static type, and renders
 * `—` (not the raw garbage string) for anything unrecognized. The Portfolio
 * page is responsible for surfacing *that* as a visible warning; this
 * component only avoids printing nonsense.
 */
export function BucketBadge({ bucket }: { bucket: string }) {
  if (!isKnownBucket(bucket)) {
    return <Badge variant="outline">{EM_DASH}</Badge>;
  }
  if (bucket === "core") {
    return <Badge variant="secondary">Core</Badge>;
  }
  return (
    <Badge
      variant="outline"
      className="border-stocklens-accent/40 text-stocklens-accent"
    >
      Sleeve
    </Badge>
  );
}
