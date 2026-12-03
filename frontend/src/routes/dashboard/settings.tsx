import { createFileRoute, useRouteContext } from '@tanstack/react-router';
import { useQuery } from '@tanstack/react-query';
import PageContainer from '@/components/layout/page-container';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { prathamApi } from '@/api/prathamaid';
import { siteConfig } from '@/config/site';

export const Route = createFileRoute('/dashboard/settings')({
  head: () => ({
    meta: [{ title: 'PrathamAid · System Settings' }]
  }),
  component: SettingsPage
});

function SettingsPage() {
  const { user } = useRouteContext({ from: '/dashboard' });

  const { data: readyz, isError } = useQuery({
    queryKey: ['prathamaid', 'readyz'],
    queryFn: prathamApi.getReadyz,
    refetchInterval: 10000
  });

  return (
    <PageContainer
      pageTitle='System Settings & Readiness'
      pageDescription='PrathamAid OPD configuration, authenticated session, and backend readiness'
    >
      <div className='grid grid-cols-1 gap-4 md:grid-cols-2'>
        <Card>
          <CardHeader>
            <CardTitle>Hospital &amp; Authenticated Session</CardTitle>
            <CardDescription>Synthetic demo mode — server-validated session</CardDescription>
          </CardHeader>
          <CardContent className='flex flex-col gap-2 text-sm'>
            <div className='flex justify-between'>
              <span className='text-muted-foreground'>Facility</span>
              <span className='font-medium'>{siteConfig.hospitalName}</span>
            </div>
            <div className='flex justify-between'>
              <span className='text-muted-foreground'>Active Shift</span>
              <span className='font-medium'>{siteConfig.shiftName}</span>
            </div>
            <div className='flex justify-between'>
              <span className='text-muted-foreground'>Signed-In User</span>
              <span className='font-medium'>{user.name}</span>
            </div>
            <div className='flex justify-between'>
              <span className='text-muted-foreground'>Role</span>
              <Badge variant='outline' className='capitalize'>
                {user.role}
              </Badge>
            </div>
            <div className='flex justify-between'>
              <span className='text-muted-foreground'>Department</span>
              <span className='font-medium'>{user.department}</span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Backend &amp; Safety Engine Status</CardTitle>
            <CardDescription>FastAPI + YAML Rules + ML Inference Readiness</CardDescription>
          </CardHeader>
          <CardContent className='flex flex-col gap-2 text-sm'>
            <div className='flex justify-between'>
              <span className='text-muted-foreground'>API Status</span>
              {isError ? (
                <Badge variant='destructive'>Unreachable</Badge>
              ) : (
                <Badge variant='outline' className='border-emerald-500/40 text-emerald-600'>
                  {readyz?.status ?? 'Checking...'}
                </Badge>
              )}
            </div>
            <div className='flex justify-between'>
              <span className='text-muted-foreground'>Rules Version</span>
              <span className='font-mono text-xs'>{readyz?.rules_version ?? '—'}</span>
            </div>
            <div className='flex justify-between'>
              <span className='text-muted-foreground'>Rules Checksum</span>
              <span className='font-mono text-xs'>{readyz?.rules_checksum ?? '—'}</span>
            </div>
            <div className='flex justify-between'>
              <span className='text-muted-foreground'>Inference Mode</span>
              <span className='font-mono text-xs'>{readyz?.mode ?? '—'}</span>
            </div>
          </CardContent>
        </Card>
      </div>
    </PageContainer>
  );
}
