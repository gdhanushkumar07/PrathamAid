import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';

const LEVEL_META: Record<
  number,
  { label: string; short: string; className: string }
> = {
  1: {
    label: 'Level 1 · Resuscitation',
    short: 'L1 · Resuscitation',
    className: 'bg-red-600 text-white border-red-700 hover:bg-red-600'
  },
  2: {
    label: 'Level 2 · Emergent',
    short: 'L2 · Emergent',
    className: 'bg-orange-500 text-white border-orange-600 hover:bg-orange-500'
  },
  3: {
    label: 'Level 3 · Urgent',
    short: 'L3 · Urgent',
    className: 'bg-amber-500/20 text-amber-800 dark:text-amber-300 border-amber-500/40'
  },
  4: {
    label: 'Level 4 · Less Urgent',
    short: 'L4 · Less Urgent',
    className: 'bg-sky-500/15 text-sky-800 dark:text-sky-300 border-sky-500/30'
  },
  5: {
    label: 'Level 5 · Non-Urgent',
    short: 'L5 · Non-Urgent',
    className: 'bg-emerald-500/15 text-emerald-800 dark:text-emerald-300 border-emerald-500/30'
  }
};

export function TriageBadge({
  level,
  compact = false,
  className
}: {
  level: number;
  compact?: boolean;
  className?: string;
}) {
  const meta = LEVEL_META[level] ?? LEVEL_META[3];
  return (
    <Badge
      variant='outline'
      className={cn('font-semibold tracking-tight whitespace-nowrap', meta.className, className)}
    >
      {compact ? meta.short : meta.label}
    </Badge>
  );
}
