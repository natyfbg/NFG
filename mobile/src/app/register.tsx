import { useMutation } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useState } from 'react';

import { OneTap } from '@/components/OneTap';
import { PasswordRating } from '@/components/PasswordRating';
import { Button, Field, Page, T, Title } from '@/components/ui';
import { useAuth } from '@/lib/auth';

export default function Register() {
  const { register, me } = useAuth();
  const router = useRouter();
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const go = useMutation({
    mutationFn: () => register(username.trim(), email.trim(), password),
    onSuccess: () => router.dismissTo('/'),
  });
  return (
    <Page top={<Title>Create account</Title>}>
      <T muted>
        {me?.kind === 'guest'
          ? 'Keeps the workouts you’ve logged on this phone, and shows them on qiltsim.com too.'
          : 'Your workouts, on this phone and on qiltsim.com.'}
      </T>
      <OneTap or />
      <Field
        label="Username"
        value={username}
        onChangeText={setUsername}
        autoComplete="username-new"
        textContentType="username"
      />
      <Field
        label="Email"
        value={email}
        onChangeText={setEmail}
        autoComplete="email"
        textContentType="emailAddress"
        keyboardType="email-address"
      />
      <Field
        label="Password"
        secret
        value={password}
        onChangeText={(typed) => {
          setPassword(typed);
          if (go.error) go.reset();
        }}
        autoComplete="new-password"
        textContentType="newPassword"
        error={go.error?.message}
      />
      {go.error ? null : <PasswordRating password={password} username={username} email={email} />}
      <Button
        title="Create account"
        busy={go.isPending}
        disabled={!username.trim() || !email.trim() || !password}
        onPress={() => go.mutate()}
      />
      <Button
        title="I already have an account"
        kind="quiet"
        onPress={() => router.replace('/sign-in')}
      />
    </Page>
  );
}
