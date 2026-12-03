import { useState } from 'react';
import { createFileRoute } from '@tanstack/react-router';
import { useQuery } from '@tanstack/react-query';
import PageContainer from '@/components/layout/page-container';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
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
import { prathamApi } from '@/api/prathamaid';
import { TriageBadge } from '@/components/clinical/triage-badge';
import { DataQualityBadge } from '@/components/clinical/data-quality-badge';

export const Route = createFileRoute('/dashboard/patients')({
  head: () => ({
    meta: [{ title: 'PrathamAid · Patients & Visit Replay' }]
  }),
  component: PatientsPage
});

function PatientsPage() {
  const [search, setSearch] = useState('');
  const [levelFilter, setLevelFilter] = useState('all');
  const [selectedVisitId, setSelectedVisitId] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ['prathamaid', 'patients', search, levelFilter],
    queryFn: () =>
      prathamApi.getPatients(search, levelFilter === 'all' ? undefined : Number(levelFilter))
  });

  const { data: detail } = useQuery({
    queryKey: ['prathamaid', 'patient-detail', selectedVisitId],
    queryFn: () => prathamApi.getPatientDetail(selectedVisitId!),
    enabled: Boolean(selectedVisitId)
  });

  const items = data?.items ?? [];

  return (
    <PageContainer
      pageTitle='Patients & Decision Replay'
      pageDescription='Search OPD visits and inspect immutable intake snapshots, rules fired, and audit trails'
      pageHeaderAction={
        <div className='flex gap-2'>
          <Input
            placeholder='Search token, complaint, dept...'
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className='h-9 w-60'
          />
          <Select value={levelFilter} onValueChange={(v) => v && setLevelFilter(v)}>
            <SelectTrigger className='h-9 w-36'>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value='all'>All Levels</SelectItem>
              <SelectItem value='1'>Level 1</SelectItem>
              <SelectItem value='2'>Level 2</SelectItem>
              <SelectItem value='3'>Level 3</SelectItem>
              <SelectItem value='4'>Level 4</SelectItem>
              <SelectItem value='5'>Level 5</SelectItem>
            </SelectContent>
          </Select>
        </div>
      }
    >
      <Card>
        <CardContent className='p-0'>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Token</TableHead>
                <TableHead>Age / Sex</TableHead>
                <TableHead>Triage Level</TableHead>
                <TableHead>Department</TableHead>
                <TableHead>Chief Complaint</TableHead>
                <TableHead>Vitals Quality</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className='text-right'>Replay</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {isLoading && (
                <TableRow>
                  <TableCell colSpan={8} className='py-8 text-center text-muted-foreground'>
                    Loading patients...
                  </TableCell>
                </TableRow>
              )}
              {!isLoading && items.length === 0 && (
                <TableRow>
                  <TableCell colSpan={8} className='py-8 text-center text-muted-foreground'>
                    No matching patient visits found.
                  </TableCell>
                </TableRow>
              )}
              {items.map((p: any) => (
                <TableRow key={p.visit_id}>
                  <TableCell className='font-mono text-xs font-semibold'>{p.token_id}</TableCell>
                  <TableCell className='text-xs'>
                    {p.age_years}y · <span className='capitalize'>{p.sex}</span>
                  </TableCell>
                  <TableCell>
                    <TriageBadge level={p.final_level} compact />
                  </TableCell>
                  <TableCell className='text-xs font-medium'>{p.department}</TableCell>
                  <TableCell className='max-w-[260px] truncate text-xs'>
                    {p.chief_complaint}
                  </TableCell>
                  <TableCell>
                    <DataQualityBadge badge={p.data_quality} />
                  </TableCell>
                  <TableCell>
                    <Badge variant='secondary' className='capitalize'>
                      {String(p.status).replace('_', ' ')}
                    </Badge>
                  </TableCell>
                  <TableCell className='text-right'>
                    <Button
                      size='sm'
                      variant='outline'
                      onClick={() => setSelectedVisitId(p.visit_id)}
                    >
                      Inspect
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <Dialog open={Boolean(selectedVisitId)} onOpenChange={(o) => !o && setSelectedVisitId(null)}>
        <DialogContent className='max-h-[85vh] max-w-2xl overflow-y-auto'>
          {detail && (
            <>
              <DialogHeader>
                <DialogTitle className='flex items-center gap-2'>
                  <span className='font-mono'>{detail.token_id}</span>
                  <TriageBadge level={detail.decision.final_level} compact />
                </DialogTitle>
                <DialogDescription>
                  Status: {detail.status} · Intake Versions: {detail.intake_versions.length}
                </DialogDescription>
              </DialogHeader>
              <div className='flex flex-col gap-4 text-xs'>
                <div>
                  <h4 className='mb-1.5 font-semibold uppercase text-muted-foreground'>
                    Intake Snapshots (Insert-Only)
                  </h4>
                  {detail.intake_versions.map((iv: any) => (
                    <div key={iv.version_no} className='mb-2 rounded-md border p-2.5'>
                      <div className='flex justify-between font-medium'>
                        <span>Version {iv.version_no} · By {iv.entered_by}</span>
                        <span>
                          BP {iv.sbp ?? '—'}/{iv.dbp ?? '—'} · HR {iv.pulse ?? '—'} · Temp{' '}
                          {iv.temp_c ?? '—'}°C · SpO2 {iv.spo2 ?? '—'}%
                        </span>
                      </div>
                      <p className='mt-1 text-muted-foreground'>{iv.complaint_raw}</p>
                    </div>
                  ))}
                </div>
                <div>
                  <h4 className='mb-1.5 font-semibold uppercase text-muted-foreground'>
                    Audit Reconstruction
                  </h4>
                  <div className='flex flex-col gap-1.5'>
                    {detail.audit_trail.map((a: any) => (
                      <div key={a.id} className='rounded border bg-muted/30 p-2'>
                        <div className='flex justify-between font-medium'>
                          <span>{a.event_type}</span>
                          <span className='text-muted-foreground'>
                            {a.actor_name} ({a.actor_role})
                          </span>
                        </div>
                        <pre className='mt-1 overflow-x-auto text-[11px] text-muted-foreground'>
                          {JSON.stringify(a.payload, null, 2)}
                        </pre>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </>
          )}
        </DialogContent>
      </Dialog>
    </PageContainer>
  );
}
