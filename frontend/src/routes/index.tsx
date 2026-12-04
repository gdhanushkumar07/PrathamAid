import { createFileRoute, Link } from '@tanstack/react-router';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle
} from '@/components/ui/card';
import { Icons } from '@/components/icons';
import { siteConfig } from '@/config/site';
import { InteractiveGridPattern } from '@/features/auth/components/interactive-grid';
import { cn } from '@/lib/utils';
import { useStoryModeStore } from '@/stores/story-mode-store';

export const Route = createFileRoute('/')({
  head: () => ({
    meta: [
      { title: 'PrathamAid — Smarter Triage. Safer Care. Faster Decisions.' },
      {
        name: 'description',
        content:
          'Intelligent OPD triage and hospital queue management platform for overloaded government hospitals.'
      }
    ]
  }),
  component: HomePage
});

const PILLARS = [
  {
    title: '60-Second Nurse Triage',
    description:
      'Keyboard-first vitals intake with explicit Not-Measured states, °C/°F ambiguity detection, and multilingual complaints (English, Hindi, Telugu, transliteration).',
    icon: Icons.firstAid,
    href: '/dashboard/triage'
  },
  {
    title: 'Deterministic Safety Engine',
    description:
      'Versioned YAML escalation rules run independently of ML. Rules can only raise urgency, and unsafe or uncertain cases abstain to Level 2.',
    icon: Icons.shieldCheck,
    href: '/dashboard/safety-rules'
  },
  {
    title: 'Prioritized Doctor Queue',
    description:
      'Live acuity-ordered queue with real-time SSE updates, atomic call-next claiming, safety SLA alerts, and non-clinical queue ageing.',
    icon: Icons.stethoscope,
    href: '/dashboard/queue'
  },
  {
    title: 'Clinical Intelligence & Audit',
    description:
      'Emergency recall tracking, asymmetric cost optimization (20x miss penalty), calibration curves, and hash-chained decision replay.',
    icon: Icons.chartBar,
    href: '/dashboard/analytics'
  }
] as const;

const HOW_IT_WORKS = [
  {
    step: '01',
    title: 'Nurse Intake & Data Quality Gate',
    detail:
      'Captures vitals and multilingual complaints in ~60s. Missing vitals stay unmeasured (never 0); impossible values or °C/°F confusion trigger re-measurement.'
  },
  {
    step: '02',
    title: 'Multilingual Red-Flag Detection',
    detail:
      'Scans English, Hindi, Telugu, and transliterated text (e.g. "seene mein dard", "gundello noppi") with conservative negation handling.'
  },
  {
    step: '03',
    title: 'Independent Rules + Cost-Sensitive ML',
    detail:
      'Versioned YAML safety rules run independently of ML scoring. An arbiter picks the most urgent safe level or abstains at Level 2 if uncertain.'
  },
  {
    step: '04',
    title: 'Prioritized Doctor Queue & Audit',
    detail:
      'Updates the live SSE doctor queue with atomic call-next locking and records every decision, override, and consultation in an immutable audit log.'
  }
] as const;

const TECH_STACK = [
  { name: 'TanStack Start + React 19', role: 'Type-safe frontend, SSR & Light Green clinical UX' },
  { name: 'Python 3.12 + FastAPI', role: 'Async triage pipeline, RBAC & Server-Sent Events' },
  { name: 'YAML + JSON Schema', role: 'Declarative, versioned, upward-only safety rules' },
  { name: 'scikit-learn + TF-IDF', role: '3-head clinical scoring & 20x asymmetric cost matrix' },
  { name: 'Google Cloud Firestore', role: 'Serverless persistence for visits, queue, auth & audit' },
  { name: 'Docker + Vercel + Render', role: 'Reproducible offline-capable stack & cloud deploy' }
] as const;

function HomePage() {
  const startStory = useStoryModeStore((s) => s.startStory);

  const handleStartStory = () => {
    startStory();
    setTimeout(() => {
      document.getElementById('problem')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 80);
  };

  return (
    <div className='relative flex min-h-screen flex-col bg-background text-foreground'>
      {/* Top Navigation */}
      <header className='sticky top-0 z-30 border-b bg-background/85 backdrop-blur'>
        <div className='mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6'>
          <Link to='/' className='flex items-center gap-2.5'>
            <div className='flex size-9 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-xs'>
              <Icons.hospital className='size-5' />
            </div>
            <div className='leading-tight'>
              <span className='block text-base font-semibold tracking-tight'>
                {siteConfig.name}
              </span>
              <span className='block text-[11px] text-muted-foreground'>
                {siteConfig.subtitle}
              </span>
            </div>
          </Link>

          <nav className='flex items-center gap-1 sm:gap-2'>
            <a
              href='#problem'
              className='hidden rounded-md px-2.5 py-1.5 text-sm font-medium text-muted-foreground hover:text-foreground md:inline-block'
            >
              Problem
            </a>
            <a
              href='#how-it-works'
              className='hidden rounded-md px-2.5 py-1.5 text-sm font-medium text-muted-foreground hover:text-foreground md:inline-block'
            >
              How It Works
            </a>
            <a
              href='#technologies'
              className='hidden rounded-md px-2.5 py-1.5 text-sm font-medium text-muted-foreground hover:text-foreground md:inline-block'
            >
              Technologies
            </a>
            <Button render={<Link to='/about' />} variant='ghost' size='sm'>
              About
            </Button>
            <Button type='button' variant='outline' size='sm' onClick={handleStartStory}>
              <Icons.sparkles className='mr-1.5 size-3.5 text-sidebar-primary' />
              Story Mode
            </Button>
            <Button render={<Link to='/dashboard' />} size='sm'>
              Launch PrathamAid
              <Icons.arrowRight className='ml-1.5 size-4' />
            </Button>
          </nav>
        </div>
      </header>

      {/* Hero Section */}
      <main className='relative flex-1 overflow-hidden'>
        <InteractiveGridPattern
          className={cn(
            'pointer-events-none opacity-45',
            'mask-[radial-gradient(600px_circle_at_center,white,transparent)]'
          )}
        />

        <section className='relative z-10 mx-auto max-w-6xl px-4 pt-16 pb-14 sm:px-6 md:pt-20 md:pb-16'>
          <div className='mx-auto max-w-3xl text-center'>
            <Badge variant='outline' className='mb-4 gap-1.5 px-3 py-1 text-xs font-medium'>
              <Icons.heartbeat className='size-3.5 text-sidebar-primary' />
              MLRIT ZENITH 2K26 · HC-01 · {siteConfig.hospitalName}
            </Badge>

            <h1 className='text-4xl font-bold tracking-tight sm:text-5xl md:text-6xl'>
              Smarter Triage.{' '}
              <span className='underline decoration-primary decoration-4 underline-offset-4'>
                Safer Care.
              </span>{' '}
              Faster Decisions.
            </h1>

            <p className='mx-auto mt-5 max-w-2xl text-base leading-relaxed text-muted-foreground sm:text-lg'>
              <strong>PrathamAid</strong> is an intelligent OPD triage and hospital queue management
              platform built for high-volume government hospitals (~800 walk-ins/day, 2 doctors) —
              ensuring critical emergencies never wait behind routine cases.
            </p>

            <div className='mt-8 flex flex-wrap items-center justify-center gap-3'>
              <Button render={<Link to='/dashboard' />} size='lg' className='px-6'>
                Get Started
                <Icons.arrowRight className='ml-2 size-4' />
              </Button>
              <Button
                render={<Link to='/dashboard/triage' />}
                variant='outline'
                size='lg'
                className='px-6'
              >
                <Icons.firstAid className='mr-2 size-4' />
                Open Nurse Triage
              </Button>
            </div>
          </div>

          {/* 4 Clinical Modules Grid */}
          <div className='mt-14 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4'>
            {PILLARS.map((pillar) => {
              const Icon = pillar.icon;
              return (
                <Card
                  key={pillar.title}
                  className='flex flex-col justify-between transition-shadow hover:shadow-md'
                >
                  <CardHeader>
                    <div className='mb-2 flex size-10 items-center justify-center rounded-lg bg-accent text-accent-foreground'>
                      <Icon className='size-5' />
                    </div>
                    <CardTitle className='text-base'>{pillar.title}</CardTitle>
                    <CardDescription className='text-xs leading-relaxed'>
                      {pillar.description}
                    </CardDescription>
                  </CardHeader>
                  <CardContent className='pt-0'>
                    <Button
                      render={<Link to={pillar.href} />}
                      variant='ghost'
                      size='sm'
                      className='-ml-2 text-xs font-medium'
                    >
                      Open module
                      <Icons.arrowRight className='ml-1 size-3.5' />
                    </Button>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </section>

        {/* Problem Statement */}
        <section id='problem' className='relative z-10 border-t bg-card/40 py-14'>
          <div className='mx-auto max-w-6xl px-4 sm:px-6'>
            <div className='grid grid-cols-1 gap-6 lg:grid-cols-12 lg:items-center'>
              <div className='lg:col-span-5'>
                <Badge variant='outline' className='mb-2 text-xs'>
                  Problem Statement · HC-01
                </Badge>
                <h2 className='text-2xl font-bold tracking-tight sm:text-3xl'>
                  800 Walk-Ins, 2 Doctors, and a First-Come-First-Served Bottleneck
                </h2>
                <p className='mt-3 text-sm leading-relaxed text-muted-foreground'>
                  In overloaded government hospital OPDs, a triage nurse has roughly 30 seconds per
                  patient. Without structured urgency scoring, a patient with chest pain or hypoxia
                  can wait behind dozens of mild cases.
                </p>
              </div>
              <div className='grid grid-cols-1 gap-3 sm:grid-cols-3 lg:col-span-7'>
                <Card>
                  <CardHeader className='pb-2'>
                    <CardTitle className='text-sm text-sidebar-primary'>P1 · Unprioritized Queue</CardTitle>
                  </CardHeader>
                  <CardContent className='text-xs text-muted-foreground'>
                    FCFS ordering ignores clinical acuity, delaying life-threatening emergencies.
                  </CardContent>
                </Card>
                <Card>
                  <CardHeader className='pb-2'>
                    <CardTitle className='text-sm text-sidebar-primary'>P2 · Multilingual Overload</CardTitle>
                  </CardHeader>
                  <CardContent className='text-xs text-muted-foreground'>
                    Code-mixed complaints (Hindi, Telugu, English) and subtle red flags are hard to
                    spot in 30 seconds.
                  </CardContent>
                </Card>
                <Card>
                  <CardHeader className='pb-2'>
                    <CardTitle className='text-sm text-sidebar-primary'>P3 · No Safety Net</CardTitle>
                  </CardHeader>
                  <CardContent className='text-xs text-muted-foreground'>
                    Missing or invalid vitals (e.g. BP=0, Temp=96°C) lack an auditable escalation
                    and abstention check.
                  </CardContent>
                </Card>
              </div>
            </div>
          </div>
        </section>

        {/* How It Works */}
        <section id='how-it-works' className='relative z-10 border-t py-14'>
          <div className='mx-auto max-w-6xl px-4 sm:px-6'>
            <div className='mb-8 max-w-2xl'>
              <Badge variant='outline' className='mb-2 text-xs'>
                How It Works
              </Badge>
              <h2 className='text-2xl font-bold tracking-tight sm:text-3xl'>
                Safety-First Triage Pipeline in Under a Second
              </h2>
            </div>
            <div className='grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4'>
              {HOW_IT_WORKS.map((item) => (
                <Card key={item.step}>
                  <CardHeader className='pb-2'>
                    <span className='font-mono text-xs font-bold text-sidebar-primary'>
                      STEP {item.step}
                    </span>
                    <CardTitle className='text-base'>{item.title}</CardTitle>
                  </CardHeader>
                  <CardContent className='text-xs leading-relaxed text-muted-foreground'>
                    {item.detail}
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        </section>

        {/* Technologies Used */}
        <section id='technologies' className='relative z-10 border-t bg-card/40 py-14'>
          <div className='mx-auto max-w-6xl px-4 sm:px-6'>
            <div className='mb-8 flex flex-wrap items-end justify-between gap-4'>
              <div>
                <Badge variant='outline' className='mb-2 text-xs'>
                  Architecture &amp; Stack
                </Badge>
                <h2 className='text-2xl font-bold tracking-tight sm:text-3xl'>
                  Technologies Used
                </h2>
              </div>
              <Button render={<Link to='/dashboard' />} size='sm'>
                Launch PrathamAid
                <Icons.arrowRight className='ml-1.5 size-4' />
              </Button>
            </div>
            <div className='grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3'>
              {TECH_STACK.map((t) => (
                <div
                  key={t.name}
                  className='flex flex-col gap-1 rounded-xl border bg-card p-4 shadow-xs'
                >
                  <div className='text-sm font-semibold'>{t.name}</div>
                  <div className='text-xs text-muted-foreground'>{t.role}</div>
                </div>
              ))}
            </div>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className='border-t bg-card/50 py-6'>
        <div className='mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-4 text-xs text-muted-foreground sm:flex-row sm:px-6'>
          <span>
            {siteConfig.name} · Team Ctrl+Alt+Defeat · Safety-First Clinical Decision Support
            (Synthetic Demo)
          </span>
          <div className='flex items-center gap-4'>
            <Link to='/about' className='hover:text-foreground'>
              About
            </Link>
            <Link to='/privacy-policy' className='hover:text-foreground'>
              Privacy Policy
            </Link>
            <Link to='/terms-of-service' className='hover:text-foreground'>
              Terms of Service
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
