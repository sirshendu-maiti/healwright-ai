import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold transition-colors",
  {
    variants: {
      variant: {
        default: "border-transparent bg-primary/15 text-primary",
        success: "border-emerald-500/30 bg-emerald-500/15 text-emerald-600 dark:text-emerald-400",
        info: "border-blue-500/30 bg-blue-500/15 text-blue-600 dark:text-blue-400",
        warning: "border-amber-500/30 bg-amber-500/15 text-amber-600 dark:text-amber-400",
        destructive: "border-red-500/30 bg-red-500/15 text-red-600 dark:text-red-400",
        outline: "border-border text-muted-foreground",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export function statusVariant(status: string): BadgeProps["variant"] {
  const s = (status || "").toLowerCase();
  if (["passed", "connected", "retry_passed", "approved"].includes(s)) return "success";
  if (["healed", "auto_healed", "running", "queued"].includes(s)) return "info";
  if (["escalated_ambiguous", "pending", "warning", "unknown"].includes(s)) return "warning";
  if (["failed", "error", "unreachable", "rejected", "rejected_low_confidence", "unhealed_no_candidates", "not_eligible", "retry_failed"].includes(s))
    return "destructive";
  return "outline";
}
