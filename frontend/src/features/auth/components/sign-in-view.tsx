import { buttonVariants } from '@/components/ui/button';
import { Icons } from '@/components/icons';
import { siteConfig } from '@/config/site';
import { cn } from '@/lib/utils';
import { Link } from '@tanstack/react-router';
import { SignInForm } from './user-auth-form';
import { InteractiveGridPattern } from './interactive-grid';

export default function SignInViewPage({ redirectTo }: { redirectTo?: string }) {
  return (
    <div className='relative flex min-h-screen flex-col items-center justify-center overflow-hidden bg-background md:grid lg:max-w-none lg:grid-cols-2 lg:px-0'>
      <Link
        to='/'
        className={cn(
          buttonVariants({ variant: 'ghost' }),
          'absolute top-4 right-4 md:top-8 md:right-8'
        )}
      >
        Back to Home
      </Link>

      {/* Left Panel — Original split-screen sidebar design adapted to PrathamAid */}
      <div className='relative hidden h-full flex-col border-r p-10 lg:flex'>
        <div className='absolute inset-0 bg-sidebar' />
        <Link
          to='/'
          className='relative z-20 flex items-center gap-2.5 text-lg font-semibold text-sidebar-foreground'
        >
          <div className='flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-xs'>
            <Icons.hospital className='size-4' />
          </div>
          <span>{siteConfig.name}</span>
        </Link>

        <InteractiveGridPattern
          className={cn(
            'mask-[radial-gradient(400px_circle_at_center,white,transparent)]',
            'inset-x-0 inset-y-[0%] h-full skew-y-12'
          )}
        />

        <div className='relative z-20 mt-auto text-sidebar-foreground'>
          <blockquote className='space-y-2'>
            <p className='text-lg font-medium'>
              &ldquo;Smarter Triage. Safer Care. Faster Decisions.&rdquo;
            </p>
            <footer className='text-sm text-sidebar-foreground/75'>
              {siteConfig.hospitalName} · Safety-First OPD Decision Support
            </footer>
          </blockquote>
        </div>
      </div>

      {/* Right Panel — Sign-In Form */}
      <div className='flex h-full items-center justify-center p-4 lg:p-8'>
        <div className='mx-auto flex w-full flex-col justify-center space-y-6 sm:w-[380px]'>
          <div className='flex flex-col space-y-2 text-center'>
            <div className='mx-auto mb-1 flex size-10 items-center justify-center rounded-lg bg-primary text-primary-foreground lg:hidden'>
              <Icons.hospital className='size-5' />
            </div>
            <h1 className='text-2xl font-semibold tracking-tight'>
              Welcome back to PrathamAid
            </h1>
            <p className='text-sm text-muted-foreground'>
              Sign in to access your hospital&apos;s intelligent triage and patient management
              workspace.
            </p>
          </div>

          <SignInForm redirectTo={redirectTo} />

          <p className='px-6 text-center text-xs text-muted-foreground'>
            Synthetic hackathon demo environment. No real patient PHI is stored.
          </p>
        </div>
      </div>
    </div>
  );
}
