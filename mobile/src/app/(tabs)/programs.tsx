import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, View } from 'react-native';

import { Icon } from '@/components/Icon';
import { OwnCard } from '@/components/OwnCard';
import { usePrograms } from '@/components/ProgramCard';
import { ProgressBar } from '@/components/ProgressBar';
import { Heading, Rail } from '@/components/Rail';
import { useTabBarSpace } from '@/components/TabBar';
import { Button, Card, Chip, Empty, Page, T, Waiting } from '@/components/ui';
import { usePrefs } from '@/lib/prefs';
import { PROGRAM_FILTERS, programSections } from '@/lib/programs';
import { legible, tint, useTheme } from '@/lib/theme';
import type { ProgramCard } from '@/lib/types';

/** 3, 4, 5 -> "3–5 days a week" */
const days = (list: number[]) => {
  if (!list.length) return '';
  const [low, high] = [Math.min(...list), Math.max(...list)];
  return low === high ? `${low} days a week` : `${low}–${high} days a week`;
};

const strip = { position: 'absolute', left: 0, right: 0, top: 0, height: 4 } as const;

export default function Programs() {
  const { data, error, refetch } = usePrograms();
  const { goal } = usePrefs();
  const router = useRouter();
  const [picked, setPicked] = useState('');
  const all = data?.items ?? [];
  const several = all.length > 4 && all.some((p) => p.goal_key);
  return (
    <Page bottom={useTabBarSpace()}>
      <T kind="title" accessibilityRole="header">
        Programs
      </T>
      {data?.items.length ? (
        <T muted style={{ marginTop: -10 }}>
          A plan for every week, so you don’t have to decide what to train each day.
        </T>
      ) : null}
      {!data ? <Waiting error={error} retry={refetch} /> : null}
      {data && !data.items.length ? (
        <Empty title="None yet" text="Programs are on their way. Sessions on Home work today." />
      ) : null}
      {/* An older server doesn't know about own programs. */}
      {!picked && all.length && all.every((p) => p.own === false) ? <OwnCard /> : null}
      {several ? (
        <Rail>
          {PROGRAM_FILTERS.map(([key, label]) => (
            <Chip key={key} label={label} on={key === picked} onPress={() => setPicked(key)} />
          ))}
        </Rail>
      ) : null}
      {programSections(all, goal, several ? picked : '').map((section) => (
        <View key={section.title} style={{ gap: 12, paddingTop: section.title ? 6 : 0 }}>
          {section.title ? <Heading title={section.title} text={section.text} /> : null}
          {section.items.map((p) => (
            <ProgramRow key={p.slug} p={p} />
          ))}
          {section.own ? (
            <Button
              title="Build another program"
              icon="plus-lg"
              kind="line"
              onPress={() => router.push('/program/build')}
              style={{ borderStyle: 'dashed' }}
            />
          ) : null}
        </View>
      ))}
    </Page>
  );
}

/** A program on its page: what it's for, how long, how often, where and for whom. */
function ProgramRow({ p }: { p: ProgramCard }) {
  const router = useRouter();
  const theme = useTheme();
  const facts = p.facts ?? [
    days(p.days_per_week),
    p.session_minutes ? `About ${p.session_minutes} min` : '',
  ];
  return (
    <Pressable
      accessibilityRole="button"
      onPress={() => router.push({ pathname: '/program/[slug]', params: { slug: p.slug } })}
      style={({ pressed }) => pressed && { opacity: 0.8 }}
    >
      <Card style={{ gap: 10, paddingTop: 20, overflow: 'hidden' }}>
        {/* A strip of its own: a thick border bends around the card's corners. */}
        <View style={[strip, { backgroundColor: tint(p.accent, theme.dark) }]} />
        <View style={{ flexDirection: 'row', gap: 12 }}>
          <View style={{ flex: 1, gap: 6 }}>
            {p.goal ? (
              <T kind="label" color={legible(p.accent, theme)}>
                {p.goal}
              </T>
            ) : null}
            <T kind="heading">{p.title}</T>
          </View>
          {p.weeks ? (
            <View style={{ alignItems: 'center' }}>
              <T kind="title" color={legible(p.accent, theme)}>
                {p.weeks}
              </T>
              <T kind="label" muted style={{ marginTop: -4 }}>
                weeks
              </T>
            </View>
          ) : null}
        </View>
        {p.summary ? (
          <T kind="small" muted numberOfLines={2}>
            {p.summary}
          </T>
        ) : null}
        {p.progress ? null : <T kind="label">{facts.filter(Boolean).join(' · ')}</T>}
        {p.progress ? (
          <View style={{ gap: 6, paddingTop: 4 }}>
            <ProgressBar percent={p.progress.percent} />
            <T kind="label">{p.progress.finished ? 'Finished' : `Next: ${p.progress.status}`}</T>
          </View>
        ) : null}
        {p.progress ? (
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
            <T kind="strong" color={theme.c.goldText}>
              {p.progress.finished ? 'Review plan' : 'Continue'}
            </T>
            <Icon name="arrow-right" size={15} color={theme.c.goldText} />
          </View>
        ) : null}
      </Card>
    </Pressable>
  );
}
