import { useRouter } from 'expo-router';
import { View } from 'react-native';

import { SourcesLink } from '@/components/SourcesLink';
import { Button, Card, Page, T } from '@/components/ui';

/** The website's About page (templates/about.html): change both. */
const WHAT: [string, string, string][] = [
  [
    '#C2562B',
    'Build a session in two taps.',
    'Pick where you train and your level, then Push, Pull, Lower or Core.',
  ],
  ['#2F64A0', 'Mix your own.', 'Choose up to six muscle groups and get exercises ranked for them.'],
  [
    '#2E8A5F',
    'Learn the movement.',
    'Every exercise has setup, steps, cues, common mistakes and safety notes.',
  ],
  [
    '#6A44A8',
    'Follow a plan.',
    'Coach’s Plans give you a week-by-week structure, so you don’t decide every day.',
  ],
  [
    '#2E8A5F',
    'Eat for your goal.',
    'High-protein recipes with the macros worked out, and a tracker for your daily numbers.',
  ],
  [
    '#C79A1E',
    'Keep what you like.',
    'Save exercises without an account. Sign up to keep them on every device.',
  ],
];

export default function About() {
  const router = useRouter();
  return (
    <Page
      top={
        <View style={{ gap: 6 }}>
          <T kind="title" accessibilityRole="header">
            Train with a plan, not a guess
          </T>
          <T muted>
            Qiltsim helps you decide what to train and how to do it well, at home, at the gym or
            both.
          </T>
        </View>
      }
    >
      <T kind="heading">What you can do here</T>
      <View style={{ gap: 14 }}>
        {WHAT.map(([color, title, text]) => (
          <View key={title} style={{ flexDirection: 'row', gap: 12 }}>
            <View style={{ width: 4, borderRadius: 2, backgroundColor: color }} />
            <View style={{ flex: 1 }}>
              <T kind="strong">{title}</T>
              <T kind="small" muted>
                {text}
              </T>
            </View>
          </View>
        ))}
      </View>
      <Card style={{ gap: 6 }}>
        <T kind="heading">Train safely</T>
        <T kind="small" muted>
          Qiltsim gives general fitness guidance, not medical advice. Start lighter than you think,
          stop if something hurts, and check with a doctor or physiotherapist if you have an injury
          or a health condition.
        </T>
        <SourcesLink title="Where our numbers come from" />
      </Card>
      <Button title="Pick a session" onPress={() => router.dismissTo('/')} />
      <Button title="Browse exercises" kind="line" onPress={() => router.dismissTo('/exercises')} />
    </Page>
  );
}
