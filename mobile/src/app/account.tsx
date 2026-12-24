import { useMutation } from '@tanstack/react-query';
import Constants from 'expo-constants';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Linking, Pressable, View } from 'react-native';

import { Icon } from '@/components/Icon';
import { RestAlertSetting } from '@/components/RestAlerts';
import { Setup } from '@/components/Setup';
import { Button, Card, Field, Page, Segmented, Sheet, T } from '@/components/ui';
import { SITE } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { ThemeChoice, Units, usePrefs } from '@/lib/prefs';
import { useTheme } from '@/lib/theme';

const THEMES: [ThemeChoice, string][] = [
  ['system', 'Phone'],
  ['light', 'Light'],
  ['dark', 'Dark'],
];
const UNITS: [Units, string][] = [
  ['imperial', 'Pounds'],
  ['metric', 'Kilograms'],
];

export default function Account() {
  const { c } = useTheme();
  const router = useRouter();
  const { me, logout, deleteAccount } = useAuth();
  const { theme, units, set } = usePrefs();
  const [asking, setAsking] = useState(false);
  const [password, setPassword] = useState('');
  const member = me?.kind === 'member';
  const out = useMutation({ mutationFn: logout });
  const remove = useMutation({ mutationFn: () => deleteAccount(password) });

  const link = (title: string, path: string) => (
    <Pressable
      accessibilityRole="link"
      onPress={() => void Linking.openURL(SITE + path)}
      style={{ flexDirection: 'row', alignItems: 'center', minHeight: 48 }}
    >
      <T style={{ flex: 1 }}>{title}</T>
      <Icon name="chevron-right" size={13} color={c.muted} />
    </Pressable>
  );

  return (
    <Page>
      <View>
        <T kind="title" accessibilityRole="header">
          {member ? me?.username : 'You’re a guest'}
        </T>
        {member ? <T muted>{me?.email}</T> : null}
      </View>

      {me && !member ? (
        <Card style={{ gap: 12 }}>
          <T kind="heading">Keep your workouts</T>
          <T muted>
            They’re only tied to this phone. With an account you won’t lose them, and they show on
            qiltsim.com too.
          </T>
          <Button title="Create account" onPress={() => router.push('/register')} />
          <Button title="Sign in" kind="line" onPress={() => router.push('/sign-in')} />
        </Card>
      ) : null}

      <Card style={{ gap: 16 }}>
        <Setup labels />
        <View style={{ gap: 6 }}>
          <T kind="label">Weights in</T>
          <Segmented
            label="Weights in"
            options={UNITS}
            value={units}
            onChange={(v) => set({ units: v })}
          />
        </View>
        <View style={{ gap: 6 }}>
          <T kind="label">Look</T>
          <Segmented
            label="Look"
            options={THEMES}
            value={theme}
            onChange={(v) => set({ theme: v })}
          />
        </View>
      </Card>

      <RestAlertSetting />

      <Card style={{ paddingVertical: 4 }}>
        {member ? link('Password and a copy of your data', '/account#your-data') : null}
        {link('Send feedback', '/feedback')}
        {link('Privacy policy', '/privacy')}
        {link('Terms', '/terms')}
      </Card>

      {member ? (
        <Button title="Sign out" kind="line" busy={out.isPending} onPress={() => out.mutate()} />
      ) : null}
      <Button
        title={member ? 'Delete account' : 'Delete my data'}
        kind="quiet"
        onPress={() => setAsking(true)}
      />
      <T kind="small" muted style={{ textAlign: 'center' }}>
        General fitness and nutrition guidance, not medical advice. Talk to a doctor before you
        start something new, and stop if it hurts.
      </T>
      <T kind="small" muted style={{ textAlign: 'center' }}>
        Qiltsim {Constants.expoConfig?.version}
      </T>

      <Sheet
        open={asking}
        onClose={() => setAsking(false)}
        title={member ? 'Delete your account?' : 'Delete your data?'}
      >
        <T muted>
          {member
            ? 'Your account and everything in it is removed: workouts, personal bests, swaps and food log. This can’t be undone.'
            : 'The workouts, swaps and food log saved from this phone are removed. This can’t be undone.'}
        </T>
        {member ? (
          <Field
            label="Your password"
            secret
            value={password}
            onChangeText={setPassword}
            autoComplete="current-password"
          />
        ) : null}
        {remove.error ? (
          <T kind="small" color={c.danger}>
            {remove.error.message}
          </T>
        ) : null}
        <Button
          title="Delete everything"
          kind="danger"
          busy={remove.isPending}
          disabled={member && !password}
          onPress={() => remove.mutate()}
        />
        <Button title="Cancel" kind="line" onPress={() => setAsking(false)} />
      </Sheet>
    </Page>
  );
}
