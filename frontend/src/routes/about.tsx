import { createFileRoute, Link } from '@tanstack/react-router';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Icons } from '@/components/icons';
import { siteConfig } from '@/config/site';
import { seo } from '@/lib/seo';

export const Route = createFileRoute('/about')({
  head: () => ({
    meta: seo({
      title: 'About · PrathamAid',
      description:
        'PrathamAid — Intelligent OPD Triage & Hospital Queue Management System built for HC-01.',
      path: '/about'
    })
  }),
  component: AboutPage
});

function AboutPage() {
  return (
    <div className='min-h-screen bg-background text-foreground'>
      <header className='sticky top-0 z-30 border-b bg-background/85 backdrop-blur'>
        <div className='mx-auto flex h-16 max-w-5xl items-center justify-between px-4 sm:px-6'>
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
          <div className='flex items-center gap-2'>
            <Button render={<Link to='/' />} variant='ghost' size='sm'>
              Home
            </Button>
            <Button render={<Link to='/dashboard' />} size='sm'>
              Launch PrathamAid
              <Icons.arrowRight className='ml-1.5 size-4' />
            </Button>
          </div>
        </div>
      </header>

      <main className='mx-auto max-w-4xl px-4 py-12 sm:px-6 lg:px-8'>
        <div className='mb-10 text-center'>
          <Badge variant='outline' className='mb-3 text-xs'>
            MLRIT ZENITH 2K26 · Healthcare Track (HC-01) · Team Ctrl+Alt+Defeat
          </Badge>
          <h1 className='text-3xl font-bold tracking-tight sm:text-4xl'>About PrathamAid</h1>
          <p className='mt-3 text-base text-muted-foreground'>
            Smarter Triage. Safer Care. Faster Decisions.
          </p>
        </div>

        <div className='space-y-6'>
          <section className='rounded-2xl border bg-card p-7 shadow-xs'>
            <h2 className='mb-2 text-lg font-semibold'>Problem Statement</h2>
            <p className='text-sm leading-relaxed text-muted-foreground'>
              Government hospital OPDs handle ~800 walk-in patients daily with as few as 2 doctors.
              Under traditional first-come-first-served queues and ~30-second manual assessments,
              critical emergencies (chest pain, severe hypoxia, stroke, obstetric danger) can wait
              behind dozens of mild cases.
            </p>
          </section>

          <section className='rounded-2xl border bg-card p-7 shadow-xs'>
            <h2 className='mb-2 text-lg font-semibold'>How PrathamAid Works</h2>
            <p className='text-sm leading-relaxed text-muted-foreground'>
              PrathamAid separates deterministic clinical safety from probabilistic ML:
            </p>
            <ul className='mt-3 list-disc space-y-1.5 pl-5 text-sm text-muted-foreground'>
              <li>
                <strong>Data Quality Gate</strong>: Flags missing, impossible (BP=0, SpO2&lt;50),
                and °C/°F ambiguous vitals without silent zero imputation.
              </li>
              <li>
                <strong>Multilingual Red-Flag Detector</strong>: Matches English, Hindi
                (Devanagari), Telugu, and transliterated complaints with conservative negation logic.
              </li>
              <li>
                <strong>Independent YAML Safety Rules</strong>: Versioned, upward-only escalation
                rules that run even when ML is unavailable.
              </li>
              <li>
                <strong>Safety Arbiter &amp; Live Queue</strong>: Uses 20x asymmetric miss-cost
                logic, abstains to Level 2 when unsafe, and feeds an atomic priority doctor queue.
              </li>
            </ul>
          </section>

          <section className='rounded-2xl border bg-card p-7 shadow-xs'>
            <h2 className='mb-2 text-lg font-semibold'>Technologies Used</h2>
            <p className='text-sm leading-relaxed text-muted-foreground'>
              Built with <strong>TanStack Start, React 19, TypeScript, Tailwind CSS</strong> on the
              frontend; <strong>Python 3.12, FastAPI, Pydantic v2, Server-Sent Events</strong> on
              the backend; <strong>YAML + JSON Schema</strong> for declarative safety rules;{' '}
              <strong>scikit-learn + TF-IDF</strong> for cost-sensitive ML; and{' '}
              <strong>Google Cloud Firestore</strong> for real-time persistence and audit logs.
            </p>
          </section>

          <section className='rounded-2xl border bg-card p-7 shadow-xs'>
            <h2 className='mb-2 text-lg font-semibold'>Clinical Safety &amp; Synthetic Data Notice</h2>
            <p className='text-sm leading-relaxed text-muted-foreground'>
              PrathamAid is a clinical decision-support prototype using synthetic data only—no real
              patient PHI is stored. Example rule thresholds are marked provisional until verified
              against the official HC-01 domain primer.
            </p>
          </section>
        </div>

        <div className='mt-10 flex flex-wrap items-center justify-center gap-3'>
          <Button render={<Link to='/dashboard' />} size='lg'>
            Launch PrathamAid
            <Icons.arrowRight className='ml-2 size-4' />
          </Button>
          <Button render={<Link to='/' />} variant='outline' size='lg'>
            Back to Home
          </Button>
        </div>
      </main>
    </div>
  );
}
