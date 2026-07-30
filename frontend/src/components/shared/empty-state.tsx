import type { LucideIcon } from "lucide-react";

/**
 * Shared empty state for placeholder screens. Copy must state what needs to
 * happen next, no apologies — front_end.md §6 / §8.
 */
export function EmptyState({
  icon: Icon,
  title,
  description,
  children,
}: {
  icon: LucideIcon;
  title: string;
  description: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-3 px-6 py-24 text-center">
      <Icon className="size-6 text-muted-foreground" strokeWidth={1.5} />
      <div className="max-w-md space-y-1.5">
        <p className="text-sm font-medium text-foreground">{title}</p>
        <p className="text-sm text-muted-foreground">{description}</p>
      </div>
      {children}
    </div>
  );
}
