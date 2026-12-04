import { useEffect, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { useLocation, useRouter } from '@tanstack/react-router';
import { useServerFn } from '@tanstack/react-start';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle
} from '@/components/ui/card';
import { Icons } from '@/components/icons';
import { authKeys } from '@/features/auth/api/queries';
import { demoLogin } from '@/features/auth/api/service';
import type { SessionUser, UserRole } from '@/features/auth/api/types';
import { STORY_STEPS, useStoryModeStore } from '@/stores/story-mode-store';

const STEP_REQUIRED_ROLE: Partial<Record<string, UserRole>> = {
  triage: 'nurse',
  queue: 'doctor',
  analytics: 'admin',
  audit: 'admin'
};

export function StoryModeGuide() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { pathname } = useLocation();
  const demoLoginFn = useServerFn(demoLogin);

  const [hydrated, setHydrated] = useState(false);
  const [navigating, setNavigating] = useState(false);

  const {
    active,
    stepIndex,
    hasSeenPrompt,
    startStory,
    stopStory,
    dismissPrompt,
    nextStep,
    prevStep
  } = useStoryModeStore();

  useEffect(() => {
    setHydrated(true);
  }, []);

  const currentStep = STORY_STEPS[stepIndex] ?? STORY_STEPS[0];

  const ensureRoleForStep = async (stepId: string) => {
    const requiredRole = STEP_REQUIRED_ROLE[stepId];
    if (!requiredRole) return;

    const cachedUser = queryClient.getQueryData<SessionUser | null>(authKeys.user);
    if (cachedUser?.role === requiredRole) return;

    const result = await demoLoginFn({ data: { role: requiredRole } });
    if (result.user) {
      queryClient.setQueryData(authKeys.user, result.user);
      await router.invalidate();
    }
  };

  const navigateToStep = async (idx: number) => {
    const target = STORY_STEPS[idx];
    if (!target) return;

    setNavigating(true);
    try {
      await ensureRoleForStep(target.id);
      if (pathname !== target.route) {
        await router.navigate({ to: target.route as any });
      }
      if (target.hash) {
        setTimeout(() => {
          document.getElementById(target.hash!)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }, 120);
      }
    } finally {
      setNavigating(false);
    }
  };

  const handleStart = async () => {
    startStory();
    await navigateToStep(0);
  };

  const handleNext = async () => {
    if (stepIndex >= STORY_STEPS.length - 1) {
      stopStory();
      return;
    }
    const nextIdx = stepIndex + 1;
    nextStep();
    await navigateToStep(nextIdx);
  };

  const handlePrev = async () => {
    const prevIdx = Math.max(0, stepIndex - 1);
    prevStep();
    await navigateToStep(prevIdx);
  };

  if (!hydrated) return null;

  // 1. First-visit welcome prompt on the public homepage
  if (!active && !hasSeenPrompt && pathname === '/') {
    return (
      <div className='fixed right-4 bottom-4 z-50 w-[calc(100vw-2rem)] max-w-sm'>
        <Card className='border-primary/60 shadow-lg'>
          <CardHeader className='pb-2'>
            <div className='flex items-center justify-between'>
              <Badge variant='outline' className='gap-1 text-[11px]'>
                <Icons.sparkles className='size-3 text-sidebar-primary' />
                Guided Tour
              </Badge>
              <button
                type='button'
                onClick={dismissPrompt}
                className='text-muted-foreground hover:text-foreground'
                aria-label='Dismiss story mode prompt'
              >
                <Icons.close className='size-4' />
              </button>
            </div>
            <CardTitle className='mt-1 text-base'>Want to try Story Mode?</CardTitle>
            <CardDescription className='text-xs leading-relaxed'>
              New to PrathamAid? Take a 7-step guided tour through the problem, architecture,
              60-second nurse triage, doctor queue, and audit trail.
            </CardDescription>
          </CardHeader>
          <CardFooter className='flex gap-2 pt-2'>
            <Button size='sm' onClick={handleStart} className='flex-1'>
              Start Story Mode
              <Icons.arrowRight className='ml-1.5 size-3.5' />
            </Button>
            <Button size='sm' variant='outline' onClick={dismissPrompt}>
              Explore myself
            </Button>
          </CardFooter>
        </Card>
      </div>
    );
  }

  // 2. Active floating Story Mode navigator
  if (!active) return null;

  const progressPct = Math.round(((stepIndex + 1) / STORY_STEPS.length) * 100);

  return (
    <div className='fixed right-4 bottom-4 z-50 w-[calc(100vw-2rem)] max-w-md'>
      <Card className='border-primary/70 shadow-xl'>
        <CardHeader className='pb-2'>
          <div className='flex items-center justify-between gap-2'>
            <Badge variant='outline' className='gap-1.5 text-[11px] font-semibold'>
              <Icons.sparkles className='size-3 text-sidebar-primary' />
              Story Mode · Step {stepIndex + 1} of {STORY_STEPS.length}
            </Badge>
            <Button
              variant='ghost'
              size='sm'
              onClick={stopStory}
              className='h-6 px-2 text-xs text-muted-foreground'
            >
              Exit
            </Button>
          </div>
          <div className='mt-2 h-1.5 w-full overflow-hidden rounded-full bg-muted'>
            <div
              className='h-full bg-sidebar-primary transition-all duration-300'
              style={{ width: `${progressPct}%` }}
            />
          </div>
          <CardTitle className='mt-2 text-sm font-semibold'>{currentStep.title}</CardTitle>
        </CardHeader>

        <CardContent className='space-y-2 pb-3 text-xs leading-relaxed'>
          <p className='text-muted-foreground'>{currentStep.description}</p>
          {currentStep.hint && (
            <div className='rounded-md border bg-accent/60 px-2.5 py-1.5 text-[11px] text-accent-foreground'>
              <strong>Tip:</strong> {currentStep.hint}
            </div>
          )}
        </CardContent>

        <CardFooter className='flex items-center justify-between gap-2 pt-1'>
          <Button
            size='sm'
            variant='outline'
            disabled={stepIndex === 0 || navigating}
            onClick={handlePrev}
          >
            <Icons.chevronLeft className='mr-1 size-3.5' />
            Back
          </Button>
          <div className='flex gap-1.5'>
            {pathname !== currentStep.route && (
              <Button
                size='sm'
                variant='secondary'
                disabled={navigating}
                onClick={() => navigateToStep(stepIndex)}
              >
                Go to step
              </Button>
            )}
            <Button size='sm' disabled={navigating} onClick={handleNext}>
              {navigating ? (
                <>
                  <Icons.spinner className='mr-1.5 size-3.5 animate-spin' />
                  Loading...
                </>
              ) : (
                <>
                  {stepIndex === STORY_STEPS.length - 1 ? 'Finish Tour' : 'Next'}
                  <Icons.arrowRight className='ml-1.5 size-3.5' />
                </>
              )}
            </Button>
          </div>
        </CardFooter>
      </Card>
    </div>
  );
}
