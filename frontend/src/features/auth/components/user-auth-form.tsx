import { useQueryClient } from '@tanstack/react-query';
import { useRouter } from '@tanstack/react-router';
import { useServerFn } from '@tanstack/react-start';
import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Separator } from '@/components/ui/separator';
import { Icons } from '@/components/icons';
import { authKeys } from '../api/queries';
import { demoLogin, signIn } from '../api/service';
import { AuthResult, getDefaultRouteForRole, UserRole } from '../api/types';
import { safeRedirectPath } from '../utils';

function FormError({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p
      role='alert'
      className='rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-xs font-medium text-destructive'
    >
      {message}
    </p>
  );
}

const DEMO_ROLES: { role: UserRole; label: string; subtitle: string }[] = [
  { role: 'nurse', label: 'Continue as Nurse', subtitle: 'Nurse Priya K.' },
  { role: 'doctor', label: 'Continue as Doctor', subtitle: 'Dr. Arjun' },
  { role: 'admin', label: 'Continue as Admin', subtitle: 'Administrator' },
  { role: 'supervisor', label: 'Continue as Supervisor', subtitle: 'Read-only Ops' }
];

export function SignInForm({ redirectTo }: { redirectTo?: string }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const signInFn = useServerFn(signIn);
  const demoLoginFn = useServerFn(demoLogin);

  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(false);
  const [loading, setLoading] = useState(false);
  const [demoLoading, setDemoLoading] = useState<UserRole | null>(null);
  const [error, setError] = useState<string | null>(null);

  const completeAuth = async (submit: () => Promise<AuthResult>) => {
    setError(null);
    try {
      const result = await submit();
      if (result.error || !result.user) {
        setError(result.error ?? 'Authentication failed.');
        return;
      }
      queryClient.setQueryData(authKeys.user, result.user);
      const roleDefault = getDefaultRouteForRole(result.user.role);
      const target =
        redirectTo && redirectTo.startsWith('/dashboard')
          ? safeRedirectPath(redirectTo)
          : roleDefault;
      await router.navigate({ href: target });
    } catch {
      setError("Couldn't reach the server. Please try again.");
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!identifier.trim() || !password) {
      setError('Enter both email/username and password.');
      return;
    }
    setLoading(true);
    try {
      await completeAuth(() =>
        signInFn({
          data: {
            identifier: identifier.trim(),
            password,
            rememberMe
          }
        })
      );
    } finally {
      setLoading(false);
    }
  };

  const handleDemo = async (role: UserRole) => {
    setDemoLoading(role);
    try {
      await completeAuth(() => demoLoginFn({ data: { role } }));
    } finally {
      setDemoLoading(null);
    }
  };

  return (
    <div className='w-full space-y-5'>
      <form noValidate className='w-full space-y-4' onSubmit={handleSubmit}>
        <div className='space-y-1.5'>
          <Label htmlFor='identifier'>Email or Username</Label>
          <Input
            id='identifier'
            type='text'
            autoComplete='username'
            placeholder='nurse@prathamaid.org or nurse'
            value={identifier}
            onChange={(e) => setIdentifier(e.target.value)}
            disabled={loading || demoLoading !== null}
            required
          />
        </div>

        <div className='space-y-1.5'>
          <div className='flex items-center justify-between'>
            <Label htmlFor='password'>Password</Label>
          </div>
          <div className='relative'>
            <Input
              id='password'
              type={showPassword ? 'text' : 'password'}
              autoComplete='current-password'
              placeholder='Enter your password'
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              disabled={loading || demoLoading !== null}
              className='pr-16'
              required
            />
            <button
              type='button'
              onClick={() => setShowPassword((v) => !v)}
              className='absolute top-1/2 right-2.5 -translate-y-1/2 text-xs font-medium text-muted-foreground hover:text-foreground'
              aria-label={showPassword ? 'Hide password' : 'Show password'}
            >
              {showPassword ? 'Hide' : 'Show'}
            </button>
          </div>
        </div>

        <label className='flex cursor-pointer items-center gap-2 text-xs text-muted-foreground'>
          <Checkbox
            checked={rememberMe}
            onCheckedChange={(c) => setRememberMe(Boolean(c))}
            disabled={loading || demoLoading !== null}
          />
          <span>Remember me for 7 days</span>
        </label>

        <FormError message={error} />

        <Button
          type='submit'
          className='w-full'
          disabled={loading || demoLoading !== null}
        >
          {loading ? (
            <>
              <Icons.spinner className='mr-2 size-4 animate-spin' />
              Signing in...
            </>
          ) : (
            'Sign in'
          )}
        </Button>
      </form>

      {/* Secondary Demo Access Section for Hackathon Judges */}
      <div className='space-y-3 pt-1'>
        <div className='relative flex items-center'>
          <Separator className='flex-1' />
          <span className='px-2.5 text-[11px] font-medium uppercase tracking-wider text-muted-foreground'>
            Demo Access
          </span>
          <Separator className='flex-1' />
        </div>

        <div className='grid grid-cols-2 gap-2'>
          {DEMO_ROLES.map((item) => (
            <Button
              key={item.role}
              type='button'
              variant='outline'
              size='sm'
              disabled={loading || demoLoading !== null}
              onClick={() => handleDemo(item.role)}
              className='h-auto flex-col items-start gap-0.5 px-3 py-2 text-left'
            >
              <span className='flex w-full items-center justify-between text-xs font-medium'>
                {item.label}
                {demoLoading === item.role && (
                  <Icons.spinner className='size-3 animate-spin' />
                )}
              </span>
              <span className='text-[10px] font-normal text-muted-foreground'>
                {item.subtitle}
              </span>
            </Button>
          ))}
        </div>
      </div>
    </div>
  );
}

export function SignUpForm() {
  return null;
}
