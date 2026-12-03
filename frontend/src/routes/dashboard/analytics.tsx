import { createFileRoute, useRouteContext } from '@tanstack/react-router';
import { useQuery } from '@tanstack/react-query';
import PageContainer from '@/components/layout/page-container';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle
} from '@/components/ui/card';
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
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from 'recharts';

export const Route = createFileRoute('/dashboard/analytics')({
  head: () => ({
    meta: [{ title: 'PrathamAid · Analytics & ML Evaluation' }]
  }),
  component: AnalyticsPage
});

function AnalyticsPage() {
  const { user } = useRouteContext({ from: '/dashboard' });
  const isAllowed = user.role === 'admin';

  const { data, isLoading } = useQuery({
    queryKey: ['prathamaid', 'metrics'],
    queryFn: prathamApi.getMetrics,
    refetchInterval: 15000,
    enabled: isAllowed
  });

  const op = data?.operational;
  const ml = data?.ml_evaluation;

  return (
    <PageContainer
      access={isAllowed}
      pageTitle='Analytics & Clinical Intelligence'
      pageDescription='Emergency recall, asymmetric cost, calibration, and operational queue performance'
      pageHeaderAction={
        ml && (
          <Badge variant={ml.is_demo_dataset ? 'secondary' : 'default'}>
            {ml.is_demo_dataset ? 'Illustrative Demo Dataset' : 'Evaluated on Held-Out Test Set'}
          </Badge>
        )
      }
    >
      <div className='flex flex-col gap-5'>
        {ml?.is_demo_dataset && (
          <Alert>
            <Icons.info className='size-4' />
            <AlertTitle>Illustrative Demo Evaluation Metrics</AlertTitle>
            <AlertDescription className='text-xs'>{ml.banner}</AlertDescription>
          </Alert>
        )}

        {/* Headline Safety & ML Metrics */}
        <div className='grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-5'>
          <Card className='border-primary/40'>
            <CardHeader>
              <CardDescription>Emergency Recall (Headline)</CardDescription>
              <CardTitle className='text-3xl font-bold tabular-nums text-emerald-600 dark:text-emerald-400'>
                {isLoading ? '—' : `${((ml?.emergency_recall ?? 0) * 100).toFixed(1)}%`}
              </CardTitle>
              <CardAction>
                <Badge variant='outline'>Target ≥ 99%</Badge>
              </CardAction>
            </CardHeader>
            <CardFooter className='text-xs text-muted-foreground'>
              95% Wilson CI: {((ml?.emergency_recall_ci_low ?? 0) * 100).toFixed(1)}% –{' '}
              {((ml?.emergency_recall_ci_high ?? 0) * 100).toFixed(1)}%
            </CardFooter>
          </Card>

          <Card>
            <CardHeader>
              <CardDescription>Asymmetric Cost / Patient</CardDescription>
              <CardTitle className='text-2xl font-semibold tabular-nums'>
                {isLoading ? '—' : ml?.asymmetric_cost_per_patient}
              </CardTitle>
            </CardHeader>
            <CardFooter className='text-xs text-muted-foreground'>
              20x under-triage vs 1x over-triage
            </CardFooter>
          </Card>

          <Card>
            <CardHeader>
              <CardDescription>Under-Triage Rate</CardDescription>
              <CardTitle className='text-2xl font-semibold tabular-nums'>
                {isLoading ? '—' : `${((ml?.under_triage_rate ?? 0) * 100).toFixed(2)}%`}
              </CardTitle>
            </CardHeader>
            <CardFooter className='text-xs text-muted-foreground'>
              {ml?.under_triage_count ?? 0} cases · Over-triage{' '}
              {((ml?.over_triage_rate ?? 0) * 100).toFixed(1)}%
            </CardFooter>
          </Card>

          <Card>
            <CardHeader>
              <CardDescription>Calibration Error (ECE)</CardDescription>
              <CardTitle className='text-2xl font-semibold tabular-nums'>
                {isLoading ? '—' : ml?.expected_calibration_error}
              </CardTitle>
            </CardHeader>
            <CardFooter className='text-xs text-muted-foreground'>
              Dept Acc {((ml?.department_accuracy ?? 0) * 100).toFixed(1)}% · Rule Cov{' '}
              {((ml?.rule_coverage ?? 0) * 100).toFixed(1)}%
            </CardFooter>
          </Card>

          <Card>
            <CardHeader>
              <CardDescription>Abstention &amp; Enrichment</CardDescription>
              <CardTitle className='text-2xl font-semibold tabular-nums'>
                {isLoading ? '—' : `${((ml?.abstention_rate ?? 0) * 100).toFixed(1)}%`}
              </CardTitle>
            </CardHeader>
            <CardFooter className='text-xs text-muted-foreground'>
              {ml?.abstention_emergency_enrichment ?? 0}x emergency enrichment · p95{' '}
              {ml?.inference_latency_p95_ms ?? 0} ms
            </CardFooter>
          </Card>
        </div>

        {/* Charts Row 1 */}
        <div className='grid grid-cols-1 gap-4 lg:grid-cols-2'>
          <Card>
            <CardHeader>
              <CardTitle>Calibration Reliability Curve</CardTitle>
              <CardDescription>Predicted emergency probability vs observed frequency</CardDescription>
            </CardHeader>
            <CardContent className='h-64'>
              <ResponsiveContainer width='100%' height='100%'>
                <LineChart data={ml?.calibration_curve ?? []}>
                  <CartesianGrid strokeDasharray='3 3' vertical={false} />
                  <XAxis dataKey='bin' fontSize={12} />
                  <YAxis domain={[0, 1]} fontSize={12} />
                  <Tooltip />
                  <Line type='monotone' dataKey='predicted' stroke='var(--muted-foreground)' strokeDasharray='4 4' name='Predicted' />
                  <Line type='monotone' dataKey='observed' stroke='var(--primary)' strokeWidth={2.5} name='Observed' />
                </LineChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Wait-Time Impact (FCFS vs PrathamAid Triage)</CardTitle>
              <CardDescription>Simulated emergency wait minutes during morning OPD peak</CardDescription>
            </CardHeader>
            <CardContent className='h-64'>
              <ResponsiveContainer width='100%' height='100%'>
                <BarChart data={ml?.wait_time_trends ?? []}>
                  <CartesianGrid strokeDasharray='3 3' vertical={false} />
                  <XAxis dataKey='hour' fontSize={12} />
                  <YAxis fontSize={12} />
                  <Tooltip />
                  <Bar dataKey='fcfs_wait' fill='var(--muted-foreground)' name='FCFS Wait (min)' radius={[4, 4, 0, 0]} />
                  <Bar dataKey='triage_emergency_wait' fill='var(--primary)' name='Triage Emergency Wait (min)' radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        </div>

        {/* Charts Row 2: Live Operational Department & Rule Firing Frequency */}
        <div className='grid grid-cols-1 gap-4 lg:grid-cols-2'>
          <Card>
            <CardHeader>
              <CardTitle>Live Department Distribution</CardTitle>
              <CardDescription>Current shift OPD referrals across departments</CardDescription>
            </CardHeader>
            <CardContent className='h-64'>
              <ResponsiveContainer width='100%' height='100%'>
                <BarChart data={op?.by_department ?? []} layout='vertical'>
                  <CartesianGrid strokeDasharray='3 3' horizontal={false} />
                  <XAxis type='number' allowDecimals={false} fontSize={12} />
                  <YAxis type='category' dataKey='department' width={120} fontSize={12} />
                  <Tooltip />
                  <Bar dataKey='count' fill='var(--primary)' radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Confusion Matrix (Triage Levels 1–5)</CardTitle>
              <CardDescription>True level (rows) vs Predicted level (columns)</CardDescription>
            </CardHeader>
            <CardContent className='p-0'>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>True \ Pred</TableHead>
                    <TableHead>L1</TableHead>
                    <TableHead>L2</TableHead>
                    <TableHead>L3</TableHead>
                    <TableHead>L4</TableHead>
                    <TableHead>L5</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {(ml?.confusion_matrix ?? []).map((row: any) => (
                    <TableRow key={row.true_level}>
                      <TableCell className='font-mono text-xs font-semibold'>
                        {row.true_level}
                      </TableCell>
                      {['L1', 'L2', 'L3', 'L4', 'L5'].map((col) => (
                        <TableCell
                          key={col}
                          className={`font-mono text-xs tabular-nums ${
                            row.true_level === col ? 'bg-primary/10 font-bold text-primary' : ''
                          }`}
                        >
                          {row[col]}
                        </TableCell>
                      ))}
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </div>
      </div>
    </PageContainer>
  );
}
