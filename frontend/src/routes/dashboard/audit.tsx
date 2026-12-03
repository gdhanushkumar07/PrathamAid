import { useState } from 'react';
import { createFileRoute, useRouteContext } from '@tanstack/react-router';
import { useQuery } from '@tanstack/react-query';
import PageContainer from '@/components/layout/page-container';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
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
import { Icons } from '@/components/icons';
import { API_BASE_URL, prathamApi } from '@/api/prathamaid';

export const Route = createFileRoute('/dashboard/audit')({
  head: () => ({
    meta: [{ title: 'PrathamAid · Audit Logs' }]
  }),
  component: AuditLogsPage
});

function AuditLogsPage() {
  const { user } = useRouteContext({ from: '/dashboard' });
  const isAllowed = user.role === 'admin';

  const [eventType, setEventType] = useState('all');
  const [role, setRole] = useState('all');
  const [tokenId, setTokenId] = useState('');

  const { data, isLoading } = useQuery({
    queryKey: ['prathamaid', 'audit', eventType, role, tokenId],
    queryFn: () => prathamApi.getAuditLogs({ event_type: eventType, role, token_id: tokenId }),
    enabled: isAllowed
  });

  const items = data?.items ?? [];

  return (
    <PageContainer
      access={isAllowed}
      pageTitle='Decision Audit Trail'
      pageDescription='Append-only hash-chained clinical audit log · Reconstruct any triage decision or override'
      pageHeaderAction={
        <div className='flex flex-wrap gap-2'>
          <Button
            variant='outline'
            size='sm'
            render={<a href={`${API_BASE_URL}/exports/overrides.csv`} download />}
          >
            <Icons.fileTypeXls className='mr-1.5 size-4' />
            Export Overrides CSV
          </Button>
          <Button
            variant='outline'
            size='sm'
            render={<a href={`${API_BASE_URL}/exports/abstentions.csv`} download />}
          >
            <Icons.fileTypeXls className='mr-1.5 size-4' />
            Export Abstentions CSV
          </Button>
        </div>
      }
    >
      <div className='flex flex-col gap-4'>
        <div className='flex flex-wrap gap-2'>
          <Input
            placeholder='Filter by Token ID (e.g. OPD-101)...'
            value={tokenId}
            onChange={(e) => setTokenId(e.target.value)}
            className='h-9 w-56'
          />
          <Select value={eventType} onValueChange={(v) => v && setEventType(v)}>
            <SelectTrigger className='h-9 w-48'>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value='all'>All Event Types</SelectItem>
              <SelectItem value='triage_decision'>Triage Decision</SelectItem>
              <SelectItem value='re_measure_decision'>Re-measure Decision</SelectItem>
              <SelectItem value='triage_override'>Triage Override</SelectItem>
              <SelectItem value='queue_call_next'>Queue Call Next</SelectItem>
              <SelectItem value='consultation_started'>Consultation Started</SelectItem>
              <SelectItem value='consultation_completed'>Consultation Completed</SelectItem>
            </SelectContent>
          </Select>
          <Select value={role} onValueChange={(v) => v && setRole(v)}>
            <SelectTrigger className='h-9 w-36'>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value='all'>All Roles</SelectItem>
              <SelectItem value='nurse'>Nurse</SelectItem>
              <SelectItem value='doctor'>Doctor</SelectItem>
              <SelectItem value='admin'>Admin</SelectItem>
            </SelectContent>
          </Select>
        </div>

        <Card>
          <CardContent className='p-0'>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Timestamp</TableHead>
                  <TableHead>Token</TableHead>
                  <TableHead>Event Type</TableHead>
                  <TableHead>Actor</TableHead>
                  <TableHead>Payload Summary</TableHead>
                  <TableHead>Hash Chain</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {isLoading && (
                  <TableRow>
                    <TableCell colSpan={6} className='py-8 text-center text-muted-foreground'>
                      Loading audit logs...
                    </TableCell>
                  </TableRow>
                )}
                {!isLoading && items.length === 0 && (
                  <TableRow>
                    <TableCell colSpan={6} className='py-8 text-center text-muted-foreground'>
                      No audit events match your filters.
                    </TableCell>
                  </TableRow>
                )}
                {items.map((ev: any) => (
                  <TableRow key={ev.id}>
                    <TableCell className='text-xs whitespace-nowrap text-muted-foreground'>
                      {new Date(ev.at).toLocaleString()}
                    </TableCell>
                    <TableCell className='font-mono text-xs font-semibold'>
                      {ev.token_id ?? '—'}
                    </TableCell>
                    <TableCell>
                      <Badge variant='outline' className='font-mono text-[11px]'>
                        {ev.event_type}
                      </Badge>
                    </TableCell>
                    <TableCell className='text-xs'>
                      {ev.actor_name}{' '}
                      <span className='text-muted-foreground'>({ev.actor_role})</span>
                    </TableCell>
                    <TableCell className='max-w-[340px] truncate font-mono text-[11px] text-muted-foreground'>
                      {JSON.stringify(ev.payload)}
                    </TableCell>
                    <TableCell className='font-mono text-[10px] text-muted-foreground'>
                      {ev.prev_hash} → {ev.row_hash}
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
