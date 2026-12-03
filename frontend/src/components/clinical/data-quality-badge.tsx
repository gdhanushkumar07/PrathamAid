import { Badge } from '@/components/ui/badge';
import { Icons } from '@/components/icons';
import { cn } from '@/lib/utils';

export function DataQualityBadge({
  badge,
  className
}: {
  badge: 'green' | 'amber' | 'red';
  className?: string;
}) {
  const config = {
    green: {
      label: 'Vitals Valid (Green)',
      icon: Icons.circleCheck,
      cls: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30'
    },
    amber: {
      label: 'Vitals Warning (Amber)',
      icon: Icons.warning,
      cls: 'bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30'
    },
    red: {
      label: 'Vitals Invalid (Red)',
      icon: Icons.alertOctagon,
      cls: 'bg-red-500/15 text-red-700 dark:text-red-300 border-red-500/30'
    }
  }[badge];

  const Icon = config.icon;
  return (
    <Badge variant='outline' className={cn('gap-1 font-medium', config.cls, className)}>
      <Icon className='size-3.5' />
      <span>{config.label}</span>
    </Badge>
  );
}
