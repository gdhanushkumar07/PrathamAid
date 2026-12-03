import { Badge } from '@/components/ui/badge';
import { Icons } from '@/components/icons';

export function RedFlagPill({
  label,
  origin,
  matchedText
}: {
  label: string;
  origin: 'lexicon' | 'learned' | 'both';
  matchedText?: string;
}) {
  const originLabel =
    origin === 'both' ? 'Lexicon + Learned' : origin === 'lexicon' ? 'Lexicon' : 'Learned';

  return (
    <Badge
      variant='outline'
      title={matchedText ? `Matched: "${matchedText}"` : undefined}
      className='gap-1.5 border-red-500/40 bg-red-500/10 py-1 text-red-700 dark:text-red-300'
    >
      <Icons.alertOctagon className='size-3.5 shrink-0' />
      <span className='font-medium'>{label}</span>
      <span className='rounded bg-red-500/20 px-1 py-0.2 text-[10px] uppercase tracking-wider'>
        {originLabel}
      </span>
    </Badge>
  );
}
