import { useRouter } from 'expo-router';
import { useState } from 'react';
import { useWindowDimensions, View } from 'react-native';

import { BuildSheet } from '@/components/BuildSheet';
import { LinkRow } from '@/components/LinkRow';
import { CoachRail } from '@/components/Picks';
import { ProgramPoster } from '@/components/Poster';
import { usePrograms } from '@/components/ProgramCard';
import { Heading, Row } from '@/components/Rail';
import { useTabBarSpace } from '@/components/TabBar';
import { Button, Chip, Empty, Page, T, Title, Waiting } from '@/components/ui';
import { usePrefs } from '@/lib/prefs';
import { PROGRAM_FILTERS, programSections } from '@/lib/programs';
import { useSaved } from '@/lib/saved';
import { gutter } from '@/lib/theme';

/** Train: one workout for today (the coach's, or their own), or a program for weeks. */
export default function Train() {
  const { data, error, refetch } = usePrograms();
  const { goal } = usePrefs();
  const router = useRouter();
  const mine = useSaved().data?.workouts.length ?? 0;
  const [picked, setPicked] = useState('');
  const [building, setBuilding] = useState(false);
  const all = data?.items ?? [];
  const several = all.length > 4 && all.some((p) => p.goal_key);
  const sections = programSections(all, goal, several ? picked : '');
  const screen = useWindowDimensions().width;
  // Two beside each other on an iPad.
  const half = screen >= 700 ? Math.floor((screen - gutter * 2 - 12) / 2) : undefined;
  const group = (section: (typeof sections)[number]) => (
    <View key={section.title} style={{ gap: 12, paddingTop: section.title ? 6 : 0 }}>
      {section.title ? <Heading title={section.title} text={section.text} /> : null}
      <View style={half ? { flexDirection: 'row', flexWrap: 'wrap', gap: 12 } : { gap: 12 }}>
        {section.items.map((p) => (
          <View key={p.slug} style={{ width: half }}>
            <ProgramPoster p={p} />
          </View>
        ))}
      </View>
    </View>
  );
  return (
    <>
      <Page
        bottom={useTabBarSpace()}
        top={
          <View style={{ gap: 6 }}>
            <Title
              action={
                <Button
                  title="Build"
                  label="Build a workout or a program"
                  icon="plus-lg"
                  kind="ink"
                  small
                  onPress={() => setBuilding(true)}
                />
              }
            >
              Train
            </Title>
            <T muted>One workout for today, or a plan for weeks.</T>
          </View>
        }
      >
        {picked ? null : sections.filter((s) => s.going).map(group)}
        {picked ? null : <CoachRail title="Coach’s workouts" text="One day, ready to start." />}
        {picked || !mine ? null : (
          <LinkRow
            title="Your workouts"
            text={[`${mine} saved`]}
            onPress={() => router.push({ pathname: '/mine', params: { tab: 'workouts' } })}
          />
        )}
        {!data ? <Waiting error={error} retry={refetch} /> : null}
        {data && !data.items.length ? (
          <Empty title="None yet" text="Programs are on their way. Sessions on Home work today." />
        ) : null}
        {all.length ? (
          <View style={{ gap: 10, paddingTop: 6 }}>
            <Heading title="Programs" text="Every week planned for you." />
            {several ? (
              <Row>
                {PROGRAM_FILTERS.map(([key, label]) => (
                  <Chip
                    key={key}
                    label={label}
                    on={key === picked}
                    onPress={() => setPicked(key)}
                  />
                ))}
              </Row>
            ) : null}
          </View>
        ) : null}
        {sections.filter((s) => !s.going).map(group)}
      </Page>
      <BuildSheet open={building} onClose={() => setBuilding(false)} />
    </>
  );
}
