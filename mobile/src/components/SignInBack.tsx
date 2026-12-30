import { useMutation } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Linking } from 'react-native';

import { Button, Field, Page, T, Title } from '@/components/ui';
import { ApiError, SITE } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { forgetVisit, LABEL, Name, secretFor } from '@/lib/signin';
import { useTheme } from '@/lib/theme';

/** Where the browser comes back to (qiltsim://apple, qiltsim://google): finishes the sign-in,
    or asks once for the password of the account that already has this address. */
export function SignInBack({ name }: { name: Name }) {
  const label = LABEL[name];
  const { c } = useTheme();
  const router = useRouter();
  const { code, error } = useLocalSearchParams<{ code?: string; error?: string }>();
  const { ready, signedIn, me, comeBack, login } = useAuth();
  const [password, setPassword] = useState('');
  const started = useRef('');
  const member = me?.kind === 'member'; // connects it to the account they're in
  const finish = useMutation({
    mutationFn: async (visit: string) =>
      comeBack({ with: name, secret: await secretFor(name), code: visit }),
    onSuccess: async () => {
      await forgetVisit(name);
      router.dismissTo(member ? '/account' : '/');
    },
  });
  const again = finish.error instanceof ApiError ? finish.error : null;
  const email =
    again?.code === 'password_needed'
      ? (again.body as { error: { email: string } }).error.email
      : '';
  const connect = useMutation({
    mutationFn: async () => {
      await login(email, password, { with: name, secret: await secretFor(name), code: code ?? '' });
      await forgetVisit(name);
    },
    onSuccess: () => router.dismissTo('/'),
  });

  const leave = () => (router.canGoBack() ? router.back() : router.replace('/'));
  useEffect(() => {
    if (!ready) return;
    if (error === 'cancelled' || (!code && !error)) leave();
    else if (code && started.current !== code) {
      started.current = code; // once a code: it's used up after that
      finish.mutate(code);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, code, error]);

  if (email) {
    return (
      <Page>
        <Title>One more step</Title>
        <T muted>
          You already have a Qiltsim account with {email}. Enter its password once, and from then on
          {label} signs you in.
        </T>
        <Field
          label="Password"
          secret
          value={password}
          onChangeText={setPassword}
          autoComplete="current-password"
          textContentType="password"
          returnKeyType="go"
          onSubmitEditing={() => password && connect.mutate()}
          error={connect.error?.message}
        />
        <Button
          title={`Sign in and connect ${label}`}
          busy={connect.isPending}
          disabled={!password}
          onPress={() => connect.mutate()}
        />
        <Button
          title="Forgot your password?"
          kind="quiet"
          onPress={() => void Linking.openURL(`${SITE}/account/forgot`)}
        />
      </Page>
    );
  }
  const problem = !error
    ? finish.error?.message
    : error === 'slow'
      ? `That took too long. Try ${label} again.`
      : `${label} didn’t answer. Try again, or use your password.`;
  return (
    <Page>
      <Title>{problem ? 'That didn’t work' : 'Signing you in'}</Title>
      {problem ? (
        <>
          <T muted>{problem}</T>
          <Button
            title={signedIn ? 'Back' : 'Back to sign in'}
            onPress={() => (signedIn ? leave() : router.replace('/sign-in'))}
          />
        </>
      ) : (
        <ActivityIndicator color={c.text} />
      )}
    </Page>
  );
}
