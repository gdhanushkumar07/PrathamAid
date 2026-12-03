import { createFileRoute, useRouteContext } from '@tanstack/react-router';
import { useQuery } from '@tanstack/react-query';
import PageContainer from '@/components/layout/page-container';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow
} from '@/components/ui/table';
import { Icons } from '@/components/icons';
import { prathamApi } from '@/api/prathamaid';
import { TriageBadge } from '@/components/clinical/triage-badge';

export const Route = createFileRoute('/dashboard/safety-rules')({
  head: () => ({
    meta: [{ title: 'PrathamAid · Safety Rules Register' }]
  }),
  component: SafetyRulesPage
});

function SafetyRulesPage() {
  const { user } = useRouteContext({ from: '/dashboard' });
  const isAllowed = user.role === 'admin';

  const { data, isLoading } = useQuery({
    queryKey: ['prathamaid', 'rules'],
    queryFn: prathamApi.getRules,
    enabled: isAllowed
  });

  const rules = data?.rules ?? [];

  return (
    <PageContainer
      access={isAllowed}
      pageTitle='Safety Rules Register'
      pageDescription='Declarative YAML escalation rules · Upward-only · Independent of ML model'
      pageHeaderAction={
        data && (
          <div className='flex items-center gap-2'>
            <Badge variant='outline'>Version {data.version}</Badge>
            <Badge variant='outline' className='font-mono'>
              SHA256: {data.checksum}
            </Badge>
          </div>
        )
      }
    >
      <div className='flex flex-col gap-4'>
        <Alert>
          <Icons.warning className='size-4' />
          <AlertTitle>Provisional Clinical Thresholds (Pending Domain Primer Verification)</AlertTitle>
          <AlertDescription className='text-xs'>
            {data?.note ||
              'Example clinical thresholds are provisional until verified against the official HC-01 domain primer. Rules are stored in versioned YAML and validated against JSON Schema.'}
          </AlertDescription>
        </Alert>

        <Card>
          <CardHeader>
            <CardTitle>Active Escalation Rules ({rules.length})</CardTitle>
            <CardDescription>
              Most urgent rule wins. No rule may lower urgency below the ML model prediction.
            </CardDescription>
          </CardHeader>
          <CardContent className='p-0'>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Rule ID</TableHead>
                  <TableHead>Name</TableHead>
                  <TableHead className='min-w-[240px]'>Trigger Condition</TableHead>
                  <TableHead>Min Level</TableHead>
                  <TableHead>Age Group</TableHead>
                  <TableHead>Department</TableHead>
                  <TableHead>Fired</TableHead>
                  <TableHead>Verification</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {isLoading && (
                  <TableRow>
                    <TableCell colSpan={8} className='py-8 text-center text-muted-foreground'>
                      Loading safety rules...
                    </TableCell>
                  </TableRow>
                )}
                {rules.map((r: any) => (
                  <TableRow key={r.rule_id}>
                    <TableCell className='font-mono text-xs font-semibold text-primary'>
                      {r.rule_id}
                    </TableCell>
                    <TableCell className='text-xs font-medium'>{r.name}</TableCell>
                    <TableCell className='text-xs text-muted-foreground'>
                      <div>{r.trigger_description}</div>
                      <code className='mt-0.5 block text-[10px] text-foreground/70'>
                        {r.condition}
                      </code>
                    </TableCell>
                    <TableCell>
                      <TriageBadge level={r.min_level} compact />
                    </TableCell>
                    <TableCell className='text-xs capitalize'>{r.age_band}</TableCell>
                    <TableCell className='text-xs'>{r.recommended_department}</TableCell>
                    <TableCell className='font-mono text-xs font-semibold tabular-nums'>
                      {r.times_fired}
                    </TableCell>
                    <TableCell>
                      {r.verified ? (
                        <Badge variant='outline' className='border-emerald-500/40 text-emerald-600'>
                          Verified
                        </Badge>
                      ) : (
                        <Badge variant='outline' className='border-amber-500/40 text-amber-600'>
                          Provisional
                        </Badge>
                      )}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      </div>
    </PageContainer>
  );
}
