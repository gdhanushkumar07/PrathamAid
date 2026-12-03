import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger
} from '@/components/ui/dropdown-menu';
import { Button } from '@/components/ui/button';
import { Icons } from '@/components/icons';
import { DemoRole, ROLE_PROFILES, useRoleStore } from '@/stores/role-store';
import { useNavigate } from '@tanstack/react-router';

const ROLE_COLORS: Record<DemoRole, string> = {
  nurse: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30',
  doctor: 'bg-sky-500/15 text-sky-700 dark:text-sky-300 border-sky-500/30',
  admin: 'bg-violet-500/15 text-violet-700 dark:text-violet-300 border-violet-500/30'
};

export function RoleSwitcher() {
  const { role, setRole } = useRoleStore();
  const navigate = useNavigate();
  const current = ROLE_PROFILES[role];

  const handleSelect = (nextRole: DemoRole) => {
    setRole(nextRole);
    if (nextRole === 'nurse') {
      navigate({ to: '/dashboard/triage' });
    } else if (nextRole === 'doctor') {
      navigate({ to: '/dashboard/queue' });
    } else {
      navigate({ to: '/dashboard/analytics' });
    }
  };

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button
            variant='outline'
            size='sm'
            className={`h-8 gap-1.5 border px-2.5 text-xs font-medium ${ROLE_COLORS[role]}`}
          />
        }
      >
        <Icons.userCheck className='size-3.5' />
        <span className='hidden sm:inline'>Role:</span>
        <span>{current.label}</span>
        <Icons.chevronDown className='size-3.5 opacity-70' />
      </DropdownMenuTrigger>
      <DropdownMenuContent align='end' className='w-64'>
        <DropdownMenuGroup>
          <DropdownMenuLabel className='text-xs text-muted-foreground'>
            Demo Role Switcher
          </DropdownMenuLabel>
          <DropdownMenuSeparator />
          {(Object.keys(ROLE_PROFILES) as DemoRole[]).map((r) => {
            const p = ROLE_PROFILES[r];
            return (
              <DropdownMenuItem
                key={r}
                onClick={() => handleSelect(r)}
                className='flex flex-col items-start gap-0.5 py-2'
              >
                <div className='flex w-full items-center justify-between font-medium'>
                  <span>{p.label}</span>
                  {role === r && <Icons.check className='size-4 text-primary' />}
                </div>
                <span className='text-xs text-muted-foreground'>{p.description}</span>
              </DropdownMenuItem>
            );
          })}
        </DropdownMenuGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
