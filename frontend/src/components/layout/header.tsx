import { Separator } from '../ui/separator';
import { Breadcrumbs } from '../breadcrumbs';
import SearchInput from '../search-input';
import { SidebarToggle } from './sidebar-toggle';
import { NotificationCenter } from '@/features/notifications/components/notification-center';
import { RoleSwitcher } from '@/components/clinical/role-switcher';
import { Badge } from '../ui/badge';
import { Icons } from '../icons';
import { siteConfig } from '@/config/site';

export default function Header() {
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
        <RoleSwitcher />
        <SearchInput />
        <NotificationCenter />
      </div>
    </header>
  );
}
