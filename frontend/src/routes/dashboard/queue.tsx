import { useEffect, useState } from 'react';
import { createFileRoute, useRouteContext } from '@tanstack/react-router';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import PageContainer from '@/components/layout/page-container';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle
} from '@/components/ui/dialog';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue
} from '@/components/ui/select';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow
} from '@/components/ui/table';
import { Icons } from '@/components/icons';
import { API_BASE_URL, prathamApi, QueueEntry } from '@/api/prathamaid';
import { TriageBadge } from '@/components/clinical/triage-badge';
import { DataQualityBadge } from '@/components/clinical/data-quality-badge';
import { RedFlagPill } from '@/components/clinical/red-flag-pill';

export const Route = createFileRoute('/dashboard/queue')({
  head: () => ({
    meta: [{ title: 'PrathamAid · Doctor Queue Management' }]
  }),
  component: DoctorQueuePage
});

function DoctorQueuePage() {
  const queryClient = useQueryClient();
  const { user } = useRouteContext({ from: '/dashboard' });
  const canActAsDoctor = user.role === 'doctor' || user.role === 'admin';

  const [deptFilter, setDeptFilter] = useState('All');
  const [sseConnected, setSseConnected] = useState(false);
  const [selectedPatient, setSelectedPatient] = useState<QueueEntry | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ['prathamaid', 'queue'],
    queryFn: () => prathamApi.getQueue(false),
    refetchInterval: sseConnected ? 15000 : 4000 // Polling fallback when SSE is down
  });

  useEffect(() => {
    const es = new EventSource(`${API_BASE_URL}/stream/queue`);
    es.onopen = () => setSseConnected(true);
    es.onmessage = () => {
      queryClient.invalidateQueries({ queryKey: ['prathamaid', 'queue'] });
    };
    es.onerror = () => {
      setSseConnected(false);
    };
    return () => {
      es.close();
    };
  }, [queryClient]);

  const callNextMutation = useMutation({
    mutationFn: () => prathamApi.callNext(user.name, deptFilter),
    onSuccess: (entry) => {
      queryClient.invalidateQueries({ queryKey: ['prathamaid', 'queue'] });
      toast.success(`Called ${entry.token_id} (Level ${entry.clinical_level}) to ${user.name}`);
    },
    onError: (err: Error) => toast.error(err.message)
  });

  const startMutation = useMutation({
    mutationFn: (visitId: string) => prathamApi.startConsultation(visitId, user.name),
    onSuccess: (entry) => {
      queryClient.invalidateQueries({ queryKey: ['prathamaid', 'queue'] });
      toast.success(`Started consultation for ${entry.token_id}`);
    },
    onError: (err: Error) => toast.error(err.message)
  });

  const completeMutation = useMutation({
    mutationFn: (visitId: string) => prathamApi.completeConsultation(visitId, user.name),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['prathamaid', 'queue'] });
      toast.success(`Completed consultation for ${res.token_id}`);
    },
    onError: (err: Error) => toast.error(err.message)
  });

  const health = data?.health;
  const items = (data?.items ?? []).filter(
    (i) => deptFilter === 'All' || i.recommended_department === deptFilter
  );

  const departments = Array.from(
    new Set(['All', ...(data?.items ?? []).map((i) => i.recommended_department)])
  );

  return (
    <PageContainer
      pageTitle='Prioritized Doctor Queue'
      pageDescription='Ordered by clinical priority (L1 → L5), then arrival time · Atomic call-next prevents duplicate claims'
      pageHeaderAction={
        <div className='flex flex-wrap items-center gap-2'>
          <Badge
            variant='outline'
            className={
              sseConnected
                ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300'
                : 'border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300'
            }
          >
            <span
              className={`mr-1.5 inline-block size-2 rounded-full ${
                sseConnected ? 'bg-emerald-500' : 'bg-amber-500'
              }`}
            />
            {sseConnected ? 'Live SSE Connected' : 'Polling Fallback (4s)'}
          </Badge>

          <Select value={deptFilter} onValueChange={(v) => v && setDeptFilter(v)}>
            <SelectTrigger className='h-9 w-44'>
              <SelectValue placeholder='Department' />
            </SelectTrigger>
            <SelectContent>
              {departments.map((d) => (
                <SelectItem key={d} value={d}>
                  {d}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>

          {canActAsDoctor && (
            <Button
              onClick={() => callNextMutation.mutate()}
              disabled={callNextMutation.isPending}
            >
              <Icons.stethoscope className='mr-1.5 size-4' />
              Call Next Patient
            </Button>
          )}
        </div>
      }
    >
      <div className='flex flex-col gap-4'>
        {/* Queue Health Strip */}
        <div className='grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-8'>
          <HealthStat label='Waiting' value={health?.total_waiting ?? 0} />
          <HealthStat label='L1 · Resus' value={health?.by_level['1'] ?? 0} accent='text-red-600' />
          <HealthStat label='L2 · Emergent' value={health?.by_level['2'] ?? 0} accent='text-orange-500' />
          <HealthStat label='L3 · Urgent' value={health?.by_level['3'] ?? 0} accent='text-amber-600' />
          <HealthStat label='L4 · Less Urg' value={health?.by_level['4'] ?? 0} accent='text-sky-600' />
          <HealthStat label='L5 · Non-Urg' value={health?.by_level['5'] ?? 0} accent='text-emerald-600' />
          <HealthStat
            label='Overdue SLA'
            value={health?.overdue_count ?? 0}
            accent={(health?.overdue_count ?? 0) > 0 ? 'text-red-600' : undefined}
          />
          <HealthStat label='Consulting' value={health?.in_consultation ?? 0} accent='text-primary' />
        </div>

        {/* Queue Table */}
        <Card>
          <CardHeader className='pb-3'>
            <CardTitle className='text-base'>Live OPD Queue</CardTitle>
          </CardHeader>
          <CardContent className='p-0'>
            <div className='overflow-x-auto'>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Token</TableHead>
                    <TableHead>Age / Sex</TableHead>
                    <TableHead>Triage Level</TableHead>
                    <TableHead className='min-w-[220px]'>Chief Complaint</TableHead>
                    <TableHead>Department</TableHead>
                    <TableHead>Wait</TableHead>
                    <TableHead>Red Flags</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className='text-right'>Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {isLoading && (
                    <TableRow>
                      <TableCell colSpan={9} className='py-8 text-center text-muted-foreground'>
                        Loading prioritized queue...
                      </TableCell>
                    </TableRow>
                  )}
                  {!isLoading && items.length === 0 && (
                    <TableRow>
                      <TableCell colSpan={9} className='py-8 text-center text-muted-foreground'>
                        No patients in queue for the selected filter.
                      </TableCell>
                    </TableRow>
                  )}
                  {items.map((item) => (
                    <TableRow
                      key={item.queue_entry_id}
                      className={
                        item.is_abstained
                          ? 'bg-orange-500/5'
                          : item.overdue_safety
                            ? 'bg-red-500/5'
                            : ''
                      }
                    >
                      <TableCell className='font-mono text-xs font-semibold'>
                        {item.token_id}
                      </TableCell>
                      <TableCell className='text-xs whitespace-nowrap'>
                        {item.age_years}y · <span className='capitalize'>{item.sex}</span>
                      </TableCell>
                      <TableCell>
                        <div className='flex flex-col gap-1'>
                          <TriageBadge level={item.clinical_level} compact />
                          {item.ageing_promoted && (
                            <span className='text-[10px] font-medium text-amber-600'>
                              ↑ Queue Ageing (Eff: L{item.effective_priority})
                            </span>
                          )}
                        </div>
                      </TableCell>
                      <TableCell className='max-w-[260px] truncate text-xs' title={item.chief_complaint}>
                        {item.chief_complaint}
                      </TableCell>
                      <TableCell className='text-xs font-medium whitespace-nowrap'>
                        {item.recommended_department}
                      </TableCell>
                      <TableCell className='text-xs tabular-nums whitespace-nowrap'>
                        <span className={item.overdue_safety ? 'font-bold text-red-600' : ''}>
                          {item.waiting_minutes}m
                        </span>
                        {item.overdue_safety && (
                          <Badge variant='destructive' className='ml-1.5 text-[10px]'>
                            Overdue
                          </Badge>
                        )}
                      </TableCell>
                      <TableCell>
                        <div className='flex flex-wrap gap-1'>
                          {item.red_flags.slice(0, 2).map((rf) => (
                            <Badge key={rf.flag_code} variant='outline' className='border-red-500/40 text-[10px] text-red-600'>
                              {rf.label}
                            </Badge>
                          ))}
                          {item.red_flags.length === 0 && (
                            <span className='text-xs text-muted-foreground'>—</span>
                          )}
                        </div>
                      </TableCell>
                      <TableCell>
                        {item.queue_status === 'needs_reassessment' ? (
                          <Badge variant='outline' className='border-orange-500/50 bg-orange-500/15 text-orange-700 dark:text-orange-300'>
                            Abstained · Reassess
                          </Badge>
                        ) : item.queue_status === 'in_consultation' ? (
                          <Badge variant='outline' className='border-sky-500/50 bg-sky-500/15 text-sky-700 dark:text-sky-300'>
                            In Consult ({item.assigned_doctor})
                          </Badge>
                        ) : (
                          <Badge variant='secondary'>Waiting</Badge>
                        )}
                      </TableCell>
                      <TableCell className='text-right whitespace-nowrap'>
                        <div className='flex justify-end gap-1.5'>
                          <Button
                            size='sm'
                            variant='ghost'
                            onClick={() => setSelectedPatient(item)}
                          >
                            Details
                          </Button>
                          {canActAsDoctor && item.queue_status === 'waiting' && (
                            <Button
                              size='sm'
                              variant='outline'
                              onClick={() => startMutation.mutate(item.visit_id)}
                              disabled={startMutation.isPending}
                            >
                              Start
                            </Button>
                          )}
                          {canActAsDoctor && item.queue_status === 'in_consultation' && (
                            <Button
                              size='sm'
                              onClick={() => completeMutation.mutate(item.visit_id)}
                              disabled={completeMutation.isPending}
                            >
                              Complete
                            </Button>
                          )}
                        </div>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Patient Triage Details Modal */}
      <Dialog open={Boolean(selectedPatient)} onOpenChange={(o) => !o && setSelectedPatient(null)}>
        <DialogContent className='max-w-lg'>
          {selectedPatient && (
            <>
              <DialogHeader>
                <DialogTitle className='flex items-center gap-2'>
                  <span className='font-mono'>{selectedPatient.token_id}</span>
                  <TriageBadge level={selectedPatient.clinical_level} compact />
                  <DataQualityBadge badge={selectedPatient.data_quality_badge} />
                </DialogTitle>
                <DialogDescription>
                  {selectedPatient.age_years}y · {selectedPatient.sex} ·{' '}
                  {selectedPatient.recommended_department} · Waiting {selectedPatient.waiting_minutes} min
                </DialogDescription>
              </DialogHeader>
              <div className='flex flex-col gap-3 text-sm'>
                <div>
                  <div className='text-xs font-semibold text-muted-foreground'>Chief Complaint</div>
                  <p className='mt-0.5 rounded-md border bg-muted/30 p-2.5'>
                    {selectedPatient.chief_complaint}
                  </p>
                </div>
                {selectedPatient.red_flags.length > 0 && (
                  <div>
                    <div className='mb-1 text-xs font-semibold text-muted-foreground'>Red Flags</div>
                    <div className='flex flex-wrap gap-1.5'>
                      {selectedPatient.red_flags.map((rf) => (
                        <RedFlagPill key={rf.flag_code} label={rf.label} origin={rf.origin} />
                      ))}
                    </div>
                  </div>
                )}
                {selectedPatient.fired_rules.length > 0 && (
                  <div>
                    <div className='mb-1 text-xs font-semibold text-muted-foreground'>Safety Rules Fired</div>
                    {selectedPatient.fired_rules.map((r) => (
                      <div key={r.rule_id} className='rounded border px-2.5 py-1.5 text-xs'>
                        <span className='font-mono font-semibold'>{r.rule_id}</span> · {r.name} (Min L{r.min_level})
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          )}
        </DialogContent>
      </Dialog>
    </PageContainer>
  );
}

function HealthStat({ label, value, accent }: { label: string; value: number; accent?: string }) {
  return (
    <Card className='p-3'>
      <div className='text-[11px] font-medium text-muted-foreground'>{label}</div>
      <div className={`mt-0.5 text-xl font-bold tabular-nums ${accent ?? ''}`}>{value}</div>
    </Card>
  );
}
