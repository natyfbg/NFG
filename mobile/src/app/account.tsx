import { useMutation, useQuery } from '@tanstack/react-query';
import Constants from 'expo-constants';
import { type Href, useRouter } from 'expo-router';
import { useState } from 'react';
import { Linking, Pressable, View } from 'react-native';

import { Icon } from '@/components/Icon';
import { usePrograms } from '@/components/ProgramCard';
import { GoogleButton, GoogleMark } from '@/components/GoogleButton';
import { MacroLog } from '@/components/MacroLog';
import { ProgressBar } from '@/components/ProgressBar';
import { Heading } from '@/components/Rail';
import { AlertSettings } from '@/components/RestAlerts';
import { Rings } from '@/components/Rings';
import { Setup } from '@/components/Setup';
import { Button, Card, Field, Page, Segmented, Sheet, T, Tag } from '@/components/ui';
import { api, SITE } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { month } from '@/lib/dates';
import { useFoodDay } from '@/lib/food';
import { useGoogleOffered } from '@/lib/google';
import { ThemeChoice, Units, usePrefs } from '@/lib/prefs';
import { useTheme } from '@/lib/theme';
import { useWaitingUpdate } from '@/lib/updates';

const THEMES: [ThemeChoice, string][] = [
  ['system', 'Auto'],
  ['light', 'Light'],
  ['dark', 'Dark'],
];
const UNITS: [Units, string][] = [
  ['imperial', 'Pounds'],
  ['metric', 'Kilograms'],
];

const avatar = {
  width: 56,
  height: 56,
  borderRadius: 28,
  alignItems: 'center',
  justifyContent: 'center',
} as const;

export default function Account() {
  const { c } = useTheme();
  const router = useRouter();
  const { me, logout, deleteAccount, disconnectGoogle } = useAuth();
  const offered = useGoogleOffered();
  const update = useWaitingUpdate();
  const { theme, units, set } = usePrefs();
  const [asking, setAsking] = useState(false);
  const [password, setPassword] = useState('');
  const member = me?.kind === 'member';
  const plans = usePrograms().data?.items.filter((p) => p.progress) ?? [];
  const { day } = useFoodDay();
  const toTracker = () => router.dismissTo({ pathname: '/food', params: { tab: 'today' } });
  const days = useQuery({
    queryKey: ['days-trained'],
    enabled: member,
    queryFn: () => api<{ days_trained?: number }>('/me', { query: { days: 1 } }),
  }).data?.days_trained;
  const out = useMutation({ mutationFn: logout });
  const off = useMutation({ mutationFn: disconnectGoogle });
  const typed = me?.has_password === false ? 'email' : 'password'; // to delete the account
  const remove = useMutation({ mutationFn: () => deleteAccount(password) });

  const go = (title: string, path: string, onPress = () => router.push(path as Href)) => (
    <Pressable
      accessibilityRole="link"
      onPress={onPress}
      style={{ flexDirection: 'row', alignItems: 'center', minHeight: 48 }}
    >
      <T style={{ flex: 1 }}>{title}</T>
      <Icon name="chevron-right" size={13} color={c.muted} />
    </Pressable>
  );
  const link = (title: string, path: string) =>
    go(title, path, () => void Linking.openURL(SITE + path));

  return (
    <Page>
      {member ? (
        <Card style={{ gap: 12 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 14 }}>
            <View style={[avatar, { backgroundColor: c.gold }]}>
              <T kind="title" color={c.onGold}>
                {me?.username?.[0]?.toUpperCase()}
              </T>
            </View>
            <View style={{ flex: 1 }}>
              <T kind="title" accessibilityRole="header" numberOfLines={1} style={{ fontSize: 23 }}>
                {me?.username}
              </T>
              <T kind="small" muted numberOfLines={1}>
                {me?.email}
              </T>
              {me?.member_since ? (
                <T kind="note" muted>
                  Member since {month(me.member_since)}
                </T>
              ) : null}
            </View>
          </View>
          {days ? (
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
              <Tag inCard label={`${days} ${days === 1 ? 'day' : 'days'} trained`} />
              <Tag
                inCard
                label={`${plans.length} ${plans.length === 1 ? 'plan' : 'plans'} in progress`}
              />
            </View>
          ) : null}
        </Card>
      ) : (
        <T kind="title" accessibilityRole="header">
          You’re a guest
        </T>
      )}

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

      {me ? (
        <View style={{ gap: 10 }}>
          <Heading
            title="Your plans"
            more="All programs"
            onMore={() => router.dismissTo('/programs')}
          />
          {plans.length ? null : <T muted>No plan yet. Pick one and it shows here.</T>}
          {plans.map((p) => (
            <Pressable
              key={p.slug}
              accessibilityRole="button"
              onPress={() => router.push({ pathname: '/program/[slug]', params: { slug: p.slug } })}
              style={({ pressed }) => pressed && { opacity: 0.7 }}
            >
              <Card style={{ gap: 8 }}>
                <T kind="strong">{p.title}</T>
                <T kind="small" muted>
                  {p.progress?.finished ? 'Finished' : `Next: ${p.progress?.status}`}
                </T>
                <ProgressBar percent={p.progress?.percent ?? 0} />
              </Card>
            </Pressable>
          ))}
        </View>
      ) : null}

      {day?.targets ? (
        <View style={{ gap: 10 }}>
          <Heading title="Macros today" more="Tracker" onMore={toTracker} />
          <Card style={{ gap: 12 }}>
            <MacroLog day={day}>
              {(pick) => <Rings totals={day.totals} targets={day.targets!} onPick={pick} />}
            </MacroLog>
          </Card>
        </View>
      ) : null}

      <Card style={{ gap: 16 }}>
        <Setup labels goals />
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

      <AlertSettings />

      {member && me?.google ? (
        <Card style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
          <GoogleMark />
          <View style={{ flex: 1 }}>
            <T kind="label">Google is connected</T>
            <T kind="small" muted numberOfLines={1}>
              {me.google}
            </T>
          </View>
          {me.has_password ? (
            <Button
              small
              title="Disconnect"
              kind="quiet"
              busy={off.isPending}
              onPress={() => off.mutate()}
            />
          ) : null}
        </Card>
      ) : member && offered ? (
        <GoogleButton title="Connect Google" />
      ) : null}

      <Card style={{ paddingVertical: 4 }}>
        {member ? link('Password and a copy of your data', '/account#your-data') : null}
        {go('About Qiltsim', '/about')}
        {go('Where our numbers come from', '/sources')}
        {go('Send feedback', '/feedback')}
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
      {update ? <Button title="Restart to update" kind="line" small onPress={update} /> : null}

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
            label={typed === 'email' ? 'Type your email to confirm' : 'Your password'}
            secret={typed === 'password'}
            value={password}
            onChangeText={setPassword}
            autoComplete={typed === 'email' ? 'off' : 'current-password'}
            keyboardType={typed === 'email' ? 'email-address' : undefined}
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
