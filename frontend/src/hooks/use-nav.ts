import { useMemo } from 'react';
import { useRouteContext } from '@tanstack/react-router';
import type { NavItem, NavGroup } from '@/types';

function canAccessItem(item: NavItem, currentRole: string): boolean {
  if (!item.access?.role) return true;
  const allowed = item.access.role.split(',').map((r) => r.trim());
  return allowed.includes(currentRole);
}

export function useFilteredNavItems(items: NavItem[]) {
  const { user } = useRouteContext({ from: '/dashboard' });
  const role = user.role;
  return useMemo(() => {
    return items
      .filter((item) => canAccessItem(item, role))
      .map((item) => {
        if (item.items && item.items.length > 0) {
          return {
            ...item,
            items: item.items.filter((sub) => canAccessItem(sub, role))
          };
        }
        return item;
      });
  }, [items, role]);
}

export function useFilteredNavGroups(groups: NavGroup[]) {
  const { user } = useRouteContext({ from: '/dashboard' });
  const role = user.role;
  return useMemo(() => {
    return groups
      .map((group) => ({
        ...group,
        items: group.items.filter((item) => canAccessItem(item, role))
      }))
      .filter((group) => group.items.length > 0);
  }, [groups, role]);
}
