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

function HomePage() {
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

          <nav className='flex items-center gap-2 sm:gap-3'>
            <Button render={<Link to='/about' />} variant='ghost' size='sm'>
              About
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

        <section className='relative z-10 mx-auto max-w-6xl px-4 pt-16 pb-14 sm:px-6 md:pt-24 md:pb-20'>
          <div className='mx-auto max-w-3xl text-center'>
            <Badge variant='outline' className='mb-4 gap-1.5 px-3 py-1 text-xs font-medium'>
              <Icons.heartbeat className='size-3.5 text-sidebar-primary' />
              MLRIT Hackathon · HC-01 · {siteConfig.hospitalName}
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
          <div className='mt-16 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4'>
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
      </main>

      {/* Footer */}
      <footer className='border-t bg-card/50 py-6'>
        <div className='mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-4 text-xs text-muted-foreground sm:flex-row sm:px-6'>
          <span>
            {siteConfig.name} · Safety-First Clinical Decision Support (Synthetic Demo)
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
