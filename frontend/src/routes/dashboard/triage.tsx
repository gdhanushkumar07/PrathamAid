import { useState } from 'react';
import { createFileRoute, Link, useRouteContext } from '@tanstack/react-router';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import PageContainer from '@/components/layout/page-container';
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle
} from '@/components/ui/card';
import { Checkbox } from '@/components/ui/checkbox';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue
} from '@/components/ui/select';
import { Separator } from '@/components/ui/separator';
import { Textarea } from '@/components/ui/textarea';
import { Icons } from '@/components/icons';
import { prathamApi, TriageDecisionResponse, TriageIntakePayload } from '@/api/prathamaid';
import { TriageBadge } from '@/components/clinical/triage-badge';
import { DataQualityBadge } from '@/components/clinical/data-quality-badge';
import { RedFlagPill } from '@/components/clinical/red-flag-pill';

export const Route = createFileRoute('/dashboard/triage')({
  head: () => ({
    meta: [{ title: 'PrathamAid · Nurse Triage Workspace' }]
  }),
  component: NurseTriagePage
});

interface VitalFieldState {
  value: string;
  notMeasured: boolean;
}

const PRESETS = [
  {
    label: 'Chest Pain (Hindi Translit)',
    age: '56',
    sex: 'male' as const,
    sbp: '92',
    dbp: '60',
    pulse: '118',
    temp: '37.1',
    tempUnit: 'C' as const,
    spo2: '88',
    complaint: 'Seene mein dard aur paseena aa raha hai, sans phoolna',
    conditions: 'Hypertension, Diabetes',
    meds: 'Metformin'
  },
  {
    label: 'Stroke Signs (FAST)',
    age: '68',
    sex: 'female' as const,
    sbp: '172',
    dbp: '96',
    pulse: '90',
    temp: '36.8',
    tempUnit: 'C' as const,
    spo2: '96',
    complaint: 'Sudden face droop, left arm weakness and slurred speech',
    conditions: 'Hypertension',
    meds: 'Amlodipine'
  },
  {
    label: 'Invalid Vital (Abstention)',
    age: '35',
    sex: 'male' as const,
    sbp: '',
    dbp: '',
    pulse: '88',
    temp: '99.4',
    tempUnit: 'C' as const,
    spo2: '35',
    complaint: 'Gundello noppi and mild dizziness',
    conditions: '',
    meds: ''
  },
  {
    label: 'Mild URI (Non-Urgent)',
    age: '22',
    sex: 'female' as const,
    sbp: '116',
    dbp: '74',
    pulse: '76',
    temp: '36.9',
    tempUnit: 'C' as const,
    spo2: '99',
    complaint: 'Mild cold and cough since 2 days',
    conditions: '',
    meds: ''
  }
];

function NurseTriagePage() {
  const queryClient = useQueryClient();
  const { user } = useRouteContext({ from: '/dashboard' });
  const isAllowed = user.role === 'nurse' || user.role === 'admin';

  const [age, setAge] = useState('45');
  const [sex, setSex] = useState<'female' | 'male' | 'other' | 'unknown'>('male');
  const [sbp, setSbp] = useState<VitalFieldState>({ value: '120', notMeasured: false });
  const [dbp, setDbp] = useState<VitalFieldState>({ value: '80', notMeasured: false });
  const [pulse, setPulse] = useState<VitalFieldState>({ value: '82', notMeasured: false });
  const [temp, setTemp] = useState<VitalFieldState>({ value: '37.0', notMeasured: false });
  const [tempUnit, setTempUnit] = useState<'C' | 'F'>('C');
  const [spo2, setSpo2] = useState<VitalFieldState>({ value: '98', notMeasured: false });
  const [complaint, setComplaint] = useState('');
  const [conditions, setConditions] = useState('');
  const [medications, setMedications] = useState('');
  const [simulateModelDown, setSimulateModelDown] = useState(false);

  const [result, setResult] = useState<TriageDecisionResponse | null>(null);
  const [remeasureVisitId, setRemeasureVisitId] = useState<string | null>(null);

  // Override dialog state
  const [overrideOpen, setOverrideOpen] = useState(false);
  const [overrideLevel, setOverrideLevel] = useState<number>(2);
  const [reasonCode, setReasonCode] = useState('clinical_judgement');
  const [reasonText, setReasonText] = useState('');

  // Client-side immediate validation warnings
  const sbpNum = !sbp.notMeasured && sbp.value !== '' ? Number(sbp.value) : null;
  const dbpNum = !dbp.notMeasured && dbp.value !== '' ? Number(dbp.value) : null;
  const bpOrderInvalid = sbpNum !== null && dbpNum !== null && sbpNum <= dbpNum;

  const triageMutation = useMutation({
    mutationFn: async (payload: TriageIntakePayload) => {
      if (remeasureVisitId) {
        return prathamApi.remeasureVisit(remeasureVisitId, payload);
      }
      return prathamApi.submitTriage(payload, crypto.randomUUID());
    },
    onSuccess: (data) => {
      setResult(data);
      setRemeasureVisitId(null);
      queryClient.invalidateQueries({ queryKey: ['prathamaid'] });
      if (data.is_abstained) {
        toast.warning(`Token ${data.token_id}: Abstention triggered — held at Level 2 for reassessment.`);
      } else {
        toast.success(`Token ${data.token_id} triaged as Level ${data.final_level} (${data.recommended_department})`);
      }
    },
    onError: (err: Error) => {
      toast.error(err.message);
    }
  });

  const overrideMutation = useMutation({
    mutationFn: async () => {
      if (!result) throw new Error('No decision selected');
      return prathamApi.overrideDecision(result.decision_id, {
        new_level: overrideLevel,
        reason_code: reasonCode,
        reason_text: reasonText,
        actor_name: user.name,
        actor_role: user.role === 'doctor' || user.role === 'supervisor' ? 'nurse' : user.role
      });
    },
    onSuccess: (res) => {
      setOverrideOpen(false);
      setReasonText('');
      if (result) {
        setResult({
          ...result,
          final_level: res.to_level,
          is_abstained: false,
          abstention_banner: null
        });
      }
      queryClient.invalidateQueries({ queryKey: ['prathamaid'] });
      toast.success(`Urgency updated: Level ${res.from_level} → Level ${res.to_level}`);
    },
    onError: (err: Error) => {
      toast.error(err.message);
    }
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!complaint.trim()) {
      toast.error('Please enter the chief complaint.');
      return;
    }
    const ageNum = Number(age);
    if (Number.isNaN(ageNum) || ageNum < 0 || ageNum > 120) {
      toast.error('Age must be between 0 and 120 years.');
      return;
    }

    const payload: TriageIntakePayload = {
      age_years: ageNum,
      sex,
      sbp: sbp.notMeasured || sbp.value === '' ? null : Number(sbp.value),
      dbp: dbp.notMeasured || dbp.value === '' ? null : Number(dbp.value),
      pulse: pulse.notMeasured || pulse.value === '' ? null : Number(pulse.value),
      temperature: temp.notMeasured || temp.value === '' ? null : Number(temp.value),
      temperature_unit: tempUnit,
      spo2: spo2.notMeasured || spo2.value === '' ? null : Number(spo2.value),
      chief_complaint: complaint.trim(),
      known_conditions: conditions.split(',').map((s) => s.trim()).filter(Boolean),
      medications: medications.split(',').map((s) => s.trim()).filter(Boolean),
      actor_role: user.role === 'doctor' || user.role === 'supervisor' ? 'nurse' : user.role,
      actor_name: user.name,
      simulate_model_down: simulateModelDown
    };
    triageMutation.mutate(payload);
  };

  const applyPreset = (p: (typeof PRESETS)[number]) => {
    setAge(p.age);
    setSex(p.sex);
    setSbp({ value: p.sbp, notMeasured: p.sbp === '' });
    setDbp({ value: p.dbp, notMeasured: p.dbp === '' });
    setPulse({ value: p.pulse, notMeasured: p.pulse === '' });
    setTemp({ value: p.temp, notMeasured: p.temp === '' });
    setTempUnit(p.tempUnit);
    setSpo2({ value: p.spo2, notMeasured: p.spo2 === '' });
    setComplaint(p.complaint);
    setConditions(p.conditions);
    setMedications(p.meds);
  };

  const isLowering = result !== null && overrideLevel > result.final_level;
  const isBelowRule =
    result !== null && result.rule_min_level !== null && overrideLevel > result.rule_min_level;

  return (
    <PageContainer
      access={isAllowed}
      pageTitle='Nurse Triage Workspace'
      pageDescription='60-second clinical intake · Multilingual complaints · Deterministic safety rules + ML arbiter'
      pageHeaderAction={
        <div className='flex flex-wrap items-center gap-2'>
          {PRESETS.map((p) => (
            <Button
              key={p.label}
              type='button'
              variant='outline'
              size='sm'
              onClick={() => applyPreset(p)}
            >
              {p.label}
            </Button>
          ))}
        </div>
      }
    >
      <div className='grid grid-cols-1 gap-6 lg:grid-cols-12'>
        {/* LEFT: 60-Second Patient Intake Form */}
        <Card className='lg:col-span-6'>
          <CardHeader>
            <div className='flex items-center justify-between'>
              <div>
                <CardTitle>
                  {remeasureVisitId ? 'Re-Measure Vitals (New Version)' : 'Patient Intake'}
                </CardTitle>
                <CardDescription>
                  Missing measurements stay unmeasured — never silently zeroed.
                </CardDescription>
              </div>
              {remeasureVisitId && (
                <Button
                  variant='ghost'
                  size='sm'
                  onClick={() => setRemeasureVisitId(null)}
                >
                  Cancel Re-measure
                </Button>
              )}
            </div>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className='flex flex-col gap-4'>
              <div className='grid grid-cols-2 gap-3'>
                <div className='space-y-1.5'>
                  <Label htmlFor='age'>Age (years)</Label>
                  <Input
                    id='age'
                    type='number'
                    step='0.1'
                    min={0}
                    max={120}
                    value={age}
                    onChange={(e) => setAge(e.target.value)}
                    required
                  />
                </div>
                <div className='space-y-1.5'>
                  <Label>Sex</Label>
                  <Select value={sex} onValueChange={(v) => setSex(v as typeof sex)}>
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value='female'>Female</SelectItem>
                      <SelectItem value='male'>Male</SelectItem>
                      <SelectItem value='other'>Other</SelectItem>
                      <SelectItem value='unknown'>Unknown</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>

              <Separator />

              {/* Vitals Grid */}
              <div className='grid grid-cols-1 gap-3 sm:grid-cols-2'>
                <VitalInput
                  id='sbp'
                  label='Systolic BP (mmHg)'
                  placeholder='e.g. 120'
                  state={sbp}
                  onChange={setSbp}
                  error={bpOrderInvalid ? 'SBP must exceed DBP' : undefined}
                />
                <VitalInput
                  id='dbp'
                  label='Diastolic BP (mmHg)'
                  placeholder='e.g. 80'
                  state={dbp}
                  onChange={setDbp}
                />
                <VitalInput
                  id='pulse'
                  label='Pulse (bpm)'
                  placeholder='e.g. 82'
                  state={pulse}
                  onChange={setPulse}
                />
                <VitalInput
                  id='spo2'
                  label='SpO2 (%)'
                  placeholder='e.g. 98'
                  state={spo2}
                  onChange={setSpo2}
                />
              </div>

              {/* Temperature with C/F toggle */}
              <div className='space-y-1.5'>
                <div className='flex items-center justify-between'>
                  <Label htmlFor='temp'>Temperature</Label>
                  <label className='flex cursor-pointer items-center gap-1.5 text-xs text-muted-foreground'>
                    <Checkbox
                      checked={temp.notMeasured}
                      onCheckedChange={(c) => setTemp({ ...temp, notMeasured: Boolean(c) })}
                    />
                    Not measured
                  </label>
                </div>
                <div className='flex gap-2'>
                  <Input
                    id='temp'
                    type='number'
                    step='0.1'
                    disabled={temp.notMeasured}
                    value={temp.notMeasured ? '' : temp.value}
                    onChange={(e) => setTemp({ ...temp, value: e.target.value })}
                    placeholder={tempUnit === 'C' ? 'e.g. 37.0' : 'e.g. 98.6'}
                  />
                  <Select value={tempUnit} onValueChange={(v) => setTempUnit(v as 'C' | 'F')}>
                    <SelectTrigger className='w-24'>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value='C'>°C</SelectItem>
                      <SelectItem value='F'>°F</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>

              <div className='space-y-1.5'>
                <Label htmlFor='complaint'>
                  Chief Complaint (English, Hindi, Telugu, or Transliteration)
                </Label>
                <Textarea
                  id='complaint'
                  rows={3}
                  value={complaint}
                  onChange={(e) => setComplaint(e.target.value)}
                  placeholder='e.g. Seene mein dard aur paseena, or gundello noppi, or chest pain...'
                  required
                />
              </div>

              <div className='grid grid-cols-1 gap-3 sm:grid-cols-2'>
                <div className='space-y-1.5'>
                  <Label htmlFor='conditions'>Known Conditions (comma-separated)</Label>
                  <Input
                    id='conditions'
                    value={conditions}
                    onChange={(e) => setConditions(e.target.value)}
                    placeholder='e.g. Hypertension, Diabetes'
                  />
                </div>
                <div className='space-y-1.5'>
                  <Label htmlFor='meds'>Current Medications</Label>
                  <Input
                    id='meds'
                    value={medications}
                    onChange={(e) => setMedications(e.target.value)}
                    placeholder='e.g. Metformin, Aspirin'
                  />
                </div>
              </div>

              <div className='flex items-center justify-between rounded-md border bg-muted/40 px-3 py-2 text-xs'>
                <label className='flex cursor-pointer items-center gap-2'>
                  <Checkbox
                    checked={simulateModelDown}
                    onCheckedChange={(c) => setSimulateModelDown(Boolean(c))}
                  />
                  <span>Simulate ML Model Unavailable (test rules-only degraded fallback)</span>
                </label>
              </div>

              <Button type='submit' size='lg' disabled={triageMutation.isPending} className='w-full'>
                {triageMutation.isPending ? (
                  <>
                    <Icons.spinner className='mr-2 size-4 animate-spin' />
                    Running Safety Rules &amp; ML Arbiter...
                  </>
                ) : (
                  <>
                    <Icons.heartbeat className='mr-2 size-4' />
                    {remeasureVisitId ? 'Re-Run Triage Assessment' : 'Run Triage & Enqueue Patient'}
                  </>
                )}
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* RIGHT: Triage Result Card */}
        <div className='flex flex-col gap-4 lg:col-span-6'>
          {!result ? (
            <Card className='flex min-h-[420px] flex-col items-center justify-center border-dashed p-8 text-center'>
              <Icons.firstAid className='mb-3 size-10 text-muted-foreground/60' />
              <h3 className='text-base font-semibold'>Ready for 60-Second Triage</h3>
              <p className='mt-1 max-w-sm text-sm text-muted-foreground'>
                Enter patient vitals and complaint on the left (or pick a preset above) to run the
                validation, red-flag, safety-rule, and ML arbiter pipeline.
              </p>
            </Card>
          ) : (
            <Card className={result.is_abstained ? 'border-orange-500 ring-1 ring-orange-500/40' : ''}>
              <CardHeader>
                <div className='flex flex-wrap items-center justify-between gap-2'>
                  <div className='flex items-center gap-2'>
                    <Badge variant='outline' className='font-mono text-xs'>
                      {result.token_id} · v{result.version_no}
                    </Badge>
                    <TriageBadge level={result.final_level} />
                    <DataQualityBadge badge={result.data_quality.badge} />
                  </div>
                  <span className='text-xs text-muted-foreground tabular-nums'>
                    {result.latency_ms} ms
                  </span>
                </div>
                <CardTitle className='mt-2 text-xl'>
                  {result.recommended_department}
                  {result.secondary_department && (
                    <span className='ml-2 text-sm font-normal text-muted-foreground'>
                      (Alt: {result.secondary_department})
                    </span>
                  )}
                </CardTitle>
                <CardDescription className='flex flex-wrap items-center gap-3 text-xs'>
                  <span>
                    Emergency Prob:{' '}
                    <strong>
                      {result.emergency_probability !== null
                        ? `${(result.emergency_probability * 100).toFixed(1)}%`
                        : 'N/A (Degraded)'}
                    </strong>
                  </span>
                  <span>·</span>
                  <span>
                    Confidence: <strong className='capitalize'>{result.confidence_band}</strong>
                  </span>
                  <span>·</span>
                  <span>
                    Queue Status: <strong className='capitalize'>{result.queue_status.replace('_', ' ')}</strong>
                  </span>
                  {result.is_demo_model && (
                    <Badge variant='secondary' className='text-[10px]'>
                      Demo Scorer
                    </Badge>
                  )}
                </CardDescription>
              </CardHeader>

              <CardContent className='flex flex-col gap-4'>
                {result.is_abstained && result.abstention_banner && (
                  <Alert variant='destructive' className='border-orange-500 bg-orange-500/10 text-orange-800 dark:text-orange-200'>
                    <Icons.warning className='size-4' />
                    <AlertTitle>Safety Abstention Triggered (Held at Level 2)</AlertTitle>
                    <AlertDescription>
                      <p className='font-medium'>{result.abstention_banner}</p>
                      <p className='mt-1 text-xs'>
                        Reasons: {result.abstention_reasons.join(', ')}
                      </p>
                    </AlertDescription>
                  </Alert>
                )}

                {result.data_quality.warnings.length > 0 && (
                  <Alert>
                    <Icons.info className='size-4' />
                    <AlertTitle>Data Quality Warnings</AlertTitle>
                    <AlertDescription className='text-xs'>
                      {result.data_quality.warnings.map((w, i) => (
                        <div key={i}>• {w}</div>
                      ))}
                    </AlertDescription>
                  </Alert>
                )}

                {/* Red Flags */}
                <div>
                  <h4 className='mb-1.5 text-xs font-semibold uppercase tracking-wider text-muted-foreground'>
                    Detected Red Flags
                  </h4>
                  {result.red_flags.length > 0 ? (
                    <div className='flex flex-wrap gap-1.5'>
                      {result.red_flags.map((rf) => (
                        <RedFlagPill
                          key={rf.flag_code}
                          label={rf.label}
                          origin={rf.origin}
                          matchedText={rf.matched_text}
                        />
                      ))}
                    </div>
                  ) : (
                    <p className='text-xs text-muted-foreground'>No red-flag symptoms detected.</p>
                  )}
                </div>

                {/* Fired Safety Rules */}
                <div>
                  <h4 className='mb-1.5 text-xs font-semibold uppercase tracking-wider text-muted-foreground'>
                    Independent Safety Rules Fired
                  </h4>
                  {result.fired_rules.length > 0 ? (
                    <div className='flex flex-col gap-1.5'>
                      {result.fired_rules.map((rule) => (
                        <div
                          key={rule.rule_id}
                          className='flex items-start justify-between rounded-md border bg-muted/30 px-2.5 py-2 text-xs'
                        >
                          <div>
                            <div className='font-medium'>
                              <span className='font-mono text-primary'>{rule.rule_id}</span> · {rule.name}
                            </div>
                            <div className='text-muted-foreground'>{rule.source_citation}</div>
                          </div>
                          <TriageBadge level={rule.min_level} compact />
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className='text-xs text-muted-foreground'>
                      No mandatory escalation rules triggered.
                    </p>
                  )}
                </div>

                {/* Model Explanation */}
                <div>
                  <h4 className='mb-1.5 text-xs font-semibold uppercase tracking-wider text-muted-foreground'>
                    Model Signals &amp; Reasoning
                  </h4>
                  <div className='flex flex-col gap-1 text-xs'>
                    {result.model_signals.map((sig, i) => (
                      <div key={i} className='flex items-start gap-2 rounded border px-2.5 py-1.5'>
                        <Badge variant='outline' className='mt-0.5 text-[10px]'>
                          {sig.impact === 'increases_urgency'
                            ? '↑ Urgency'
                            : sig.impact === 'decreases_urgency'
                              ? '↓ Urgency'
                              : 'Neutral'}
                        </Badge>
                        <div>
                          <span className='font-medium'>{sig.signal}:</span>{' '}
                          <span className='text-muted-foreground'>{sig.detail}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Checked & Not Present */}
                {result.checked_and_not_present.length > 0 && (
                  <div className='text-xs text-muted-foreground'>
                    <span className='font-medium text-foreground'>Checked &amp; Not Present: </span>
                    {result.checked_and_not_present.slice(0, 6).join(', ')}
                    {result.checked_and_not_present.length > 6 &&
                      ` (+${result.checked_and_not_present.length - 6} more)`}
                  </div>
                )}

                <Separator />

                {/* Action Bar */}
                <div className='flex flex-wrap gap-2'>
                  <Button
                    render={<Link to='/dashboard/queue' />}
                    size='sm'
                  >
                    <Icons.check className='mr-1.5 size-4' />
                    Accept &amp; View Queue
                  </Button>
                  <Button
                    type='button'
                    variant='outline'
                    size='sm'
                    onClick={() => {
                      setOverrideLevel(result.final_level);
                      setOverrideOpen(true);
                    }}
                  >
                    <Icons.edit className='mr-1.5 size-4' />
                    Override Level
                  </Button>
                  <Button
                    type='button'
                    variant='outline'
                    size='sm'
                    onClick={() => {
                      setRemeasureVisitId(result.visit_id);
                      toast.info('Update the vitals on the left and submit to re-measure.');
                    }}
                  >
                    <Icons.refresh className='mr-1.5 size-4' />
                    Request Re-measurement
                  </Button>
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      </div>

      {/* Override Dialog */}
      <Dialog open={overrideOpen} onOpenChange={setOverrideOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Override Triage Urgency</DialogTitle>
            <DialogDescription>
              Raising urgency requires no reason. Lowering urgency requires a mandatory explanation
              and is logged for weekly safety review.
            </DialogDescription>
          </DialogHeader>
          <div className='flex flex-col gap-3 py-2'>
            <div className='space-y-1.5'>
              <Label>New Triage Level</Label>
              <Select
                value={String(overrideLevel)}
                onValueChange={(v) => setOverrideLevel(Number(v))}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value='1'>Level 1 · Resuscitation</SelectItem>
                  <SelectItem value='2'>Level 2 · Emergent</SelectItem>
                  <SelectItem value='3'>Level 3 · Urgent</SelectItem>
                  <SelectItem value='4'>Level 4 · Less Urgent</SelectItem>
                  <SelectItem value='5'>Level 5 · Non-Urgent</SelectItem>
                </SelectContent>
              </Select>
            </div>

            {isBelowRule && (
              <Alert variant='destructive'>
                <Icons.warning className='size-4' />
                <AlertTitle>Overriding Below Fired Safety Rule</AlertTitle>
                <AlertDescription className='text-xs'>
                  A deterministic rule required Level {result?.rule_min_level} or higher. This
                  override will be flagged as high-severity for clinical audit.
                </AlertDescription>
              </Alert>
            )}

            {isLowering && (
              <>
                <div className='space-y-1.5'>
                  <Label>Coded Reason</Label>
                  <Select value={reasonCode} onValueChange={(v) => v && setReasonCode(v)}>
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value='clinical_judgement'>Clinical Judgement</SelectItem>
                      <SelectItem value='chronic_baseline'>Chronic / Known Baseline</SelectItem>
                      <SelectItem value='probe_artifact'>Sensor / Probe Artifact</SelectItem>
                      <SelectItem value='patient_stable_recheck'>Stable on Recheck</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className='space-y-1.5'>
                  <Label>Mandatory Explanation</Label>
                  <Textarea
                    rows={3}
                    value={reasonText}
                    onChange={(e) => setReasonText(e.target.value)}
                    placeholder='Explain why urgency is being lowered...'
                    required
                  />
                </div>
              </>
            )}
          </div>
          <DialogFooter>
            <Button variant='outline' onClick={() => setOverrideOpen(false)}>
              Cancel
            </Button>
            <Button
              onClick={() => overrideMutation.mutate()}
              disabled={
                overrideMutation.isPending ||
                (result !== null && overrideLevel === result.final_level) ||
                (isLowering && !reasonText.trim())
              }
            >
              Confirm Override
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </PageContainer>
  );
}

function VitalInput({
  id,
  label,
  placeholder,
  state,
  onChange,
  error
}: {
  id: string;
  label: string;
  placeholder: string;
  state: VitalFieldState;
  onChange: (next: VitalFieldState) => void;
  error?: string;
}) {
  return (
    <div className='space-y-1.5'>
      <div className='flex items-center justify-between'>
        <Label htmlFor={id}>{label}</Label>
        <label className='flex cursor-pointer items-center gap-1.5 text-xs text-muted-foreground'>
          <Checkbox
            checked={state.notMeasured}
            onCheckedChange={(c) => onChange({ ...state, notMeasured: Boolean(c) })}
          />
          Not measured
        </label>
      </div>
      <Input
        id={id}
        type='number'
        step='any'
        disabled={state.notMeasured}
        value={state.notMeasured ? '' : state.value}
        onChange={(e) => onChange({ ...state, value: e.target.value })}
        placeholder={state.notMeasured ? 'Not measured' : placeholder}
        className={error ? 'border-red-500' : ''}
      />
      {error && <p className='text-xs text-red-500'>{error}</p>}
    </div>
  );
}
