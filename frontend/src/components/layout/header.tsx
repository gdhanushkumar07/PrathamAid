import { Separator } from '../ui/separator';
import { Breadcrumbs } from '../breadcrumbs';
import SearchInput from '../search-input';
import { SidebarToggle } from './sidebar-toggle';
import { NotificationCenter } from '@/features/notifications/components/notification-center';
import { Badge } from '../ui/badge';
import { Button } from '../ui/button';
import { Icons } from '../icons';
import { siteConfig } from '@/config/site';
import { useRouteContext } from '@tanstack/react-router';
import { useSignOut } from '@/features/auth/hooks/use-sign-out';
import { useStoryModeStore } from '@/stores/story-mode-store';

const ROLE_LABELS: Record<string, string> = {
  nurse: 'Triage Nurse',
  doctor: 'OPD Doctor',
  admin: 'Admin / Auditor',
  supervisor: 'Shift Supervisor'
};

export default function Header() {
  const { user } = useRouteContext({ from: '/dashboard' });
  const signOut = useSignOut();
  const startStory = useStoryModeStore((s) => s.startStory);
  const today = new Date().toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric'
  });

  return (
    <header className='flex h-14 shrink-0 items-center gap-3 border-b px-3 md:px-4'>
      <div className='flex min-w-0 flex-1 items-center gap-2'>
        <SidebarToggle />
        <Separator
          orientation='vertical'
          className='mr-1.5 ml-1 data-vertical:h-4 data-vertical:self-center'
        />
        <Breadcrumbs />
        <Badge
          variant='outline'
          className='ml-2 hidden gap-1.5 text-xs font-normal text-muted-foreground lg:inline-flex'
        >
          <Icons.calendar className='size-3.5' />
          <span>{today}</span>
          <span>·</span>
          <span>{siteConfig.shiftName}</span>
        </Badge>
      </div>

      <div className='flex shrink-0 items-center gap-2'>
        <Badge variant='outline' className='hidden gap-1.5 px-2.5 py-1 text-xs font-medium sm:inline-flex'>
          <Icons.userCheck className='size-3.5 text-sidebar-primary' />
          <span>{user.name}</span>
          <span className='text-muted-foreground'>·</span>
          <span className='text-muted-foreground'>{ROLE_LABELS[user.role] ?? user.role}</span>
        </Badge>
        <SearchInput />
        <Button
          variant='outline'
          size='sm'
          onClick={startStory}
          title='Start guided Story Mode'
          className='hidden h-8 gap-1.5 px-2.5 text-xs sm:inline-flex'
        >
          <Icons.sparkles className='size-3.5 text-sidebar-primary' />
          <span>Story Mode</span>
        </Button>
        <NotificationCenter />
        <Button
          variant='ghost'
          size='sm'
          onClick={signOut}
          title='Sign out'
          className='h-8 gap-1.5 px-2 text-xs text-muted-foreground hover:text-foreground'
        >
          <Icons.logout className='size-3.5' />
          <span className='hidden md:inline'>Sign out</span>
        </Button>
      </div>
    </header>
  );
}
