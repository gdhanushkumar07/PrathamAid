import { createFileRoute, useRouteContext } from '@tanstack/react-router';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import PageContainer from '@/components/layout/page-container';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow
} from '@/components/ui/table';
import { prathamApi } from '@/api/prathamaid';

export const Route = createFileRoute('/dashboard/users')({
  head: () => ({
    meta: [{ title: 'PrathamAid · User Management' }]
  }),
  component: UsersPage
});

function UsersPage() {
  const { user } = useRouteContext({ from: '/dashboard' });
  const queryClient = useQueryClient();
  const isAllowed = user.role === 'admin';

  const { data, isLoading } = useQuery({
    queryKey: ['prathamaid', 'users'],
    queryFn: prathamApi.getUsers,
    enabled: isAllowed
  });

  const toggleMutation = useMutation({
    mutationFn: (userId: string) => prathamApi.toggleUserActive(userId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['prathamaid', 'users'] });
      toast.success('User status updated and audited.');
    },
    onError: (err: Error) => toast.error(err.message)
  });

  const users = data?.items ?? [];

  return (
    <PageContainer
      access={isAllowed}
      pageTitle='User & Role Management'
      pageDescription='Hospital OPD accounts and role-based access control (Admin only)'
    >
      <Card>
        <CardHeader>
          <CardTitle>Registered OPD Accounts ({users.length})</CardTitle>
          <CardDescription>
            Each account authenticates with hashed credentials and receives a server-validated session.
          </CardDescription>
        </CardHeader>
        <CardContent className='p-0'>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Display Name</TableHead>
                <TableHead>Username</TableHead>
                <TableHead>Email</TableHead>
                <TableHead>Role</TableHead>
                <TableHead>Department</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className='text-right'>Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {isLoading && (
                <TableRow>
                  <TableCell colSpan={7} className='py-8 text-center text-muted-foreground'>
                    Loading user accounts...
                  </TableCell>
                </TableRow>
              )}
              {users.map((u: any) => (
                <TableRow key={u.id}>
                  <TableCell className='text-xs font-medium'>{u.display_name}</TableCell>
                  <TableCell className='font-mono text-xs'>{u.username}</TableCell>
                  <TableCell className='text-xs text-muted-foreground'>{u.email}</TableCell>
                  <TableCell>
                    <Badge variant='outline' className='capitalize'>
                      {u.role}
                    </Badge>
                  </TableCell>
                  <TableCell className='text-xs'>{u.department}</TableCell>
                  <TableCell>
                    {u.is_active ? (
                      <Badge variant='outline' className='border-emerald-500/40 text-emerald-700'>
                        Active
                      </Badge>
                    ) : (
                      <Badge variant='destructive'>Disabled</Badge>
                    )}
                  </TableCell>
                  <TableCell className='text-right'>
                    <Button
                      size='sm'
                      variant='outline'
                      disabled={u.id === user.id || toggleMutation.isPending}
                      onClick={() => toggleMutation.mutate(u.id)}
                    >
                      {u.is_active ? 'Disable' : 'Enable'}
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </PageContainer>
  );
}
