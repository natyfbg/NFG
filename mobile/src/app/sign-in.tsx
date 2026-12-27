import { useMutation } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Linking } from 'react-native';

import { GoogleButton } from '@/components/GoogleButton';
import { Button, Field, Page, T, Title } from '@/components/ui';
import { SITE } from '@/lib/api';
import { useAuth } from '@/lib/auth';

export default function SignIn() {
  const { login, me } = useAuth();
  const router = useRouter();
  const [identity, setIdentity] = useState('');
  const [password, setPassword] = useState('');
  const go = useMutation({
    mutationFn: () => login(identity.trim(), password),
    onSuccess: () => router.dismissTo('/'),
  });
  return (
    <Page>
      <Title>Sign in</Title>
      {me?.kind === 'guest' ? (
        <T muted>The workouts you logged on this phone move to your account.</T>
      ) : null}
      <GoogleButton or />
      <Field
        label="Email or username"
        value={identity}
        onChangeText={setIdentity}
        autoComplete="username"
        textContentType="username"
        keyboardType="email-address"
        returnKeyType="next"
      />
      <Field
        label="Password"
        secret
        value={password}
        onChangeText={setPassword}
        autoComplete="current-password"
        textContentType="password"
        returnKeyType="go"
        onSubmitEditing={() => identity && password && go.mutate()}
        error={go.error?.message}
      />
      <Button
        title="Sign in"
        busy={go.isPending}
        disabled={!identity.trim() || !password}
        onPress={() => go.mutate()}
      />
      <Button
        title="Forgot your password?"
        kind="quiet"
        onPress={() => void Linking.openURL(`${SITE}/account/forgot`)}
      />
      <Button title="Create an account" kind="line" onPress={() => router.replace('/register')} />
    </Page>
  );
}
