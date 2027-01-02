import { useRouter } from 'expo-router';
import { useState } from 'react';
import { useWindowDimensions, View } from 'react-native';

import { BuildSheet } from '@/components/BuildSheet';
import { CoachRail } from '@/components/Picks';
import { ProgramPoster } from '@/components/Poster';
import { usePrograms } from '@/components/ProgramCard';
import { Heading, Rail, Row } from '@/components/Rail';
import { useTabBarSpace } from '@/components/TabBar';
import { OwnTile } from '@/components/Thing';
import { Button, Chip, Empty, Page, Title, Waiting } from '@/components/ui';
import { usePrefs } from '@/lib/prefs';
import { PROGRAM_FILTERS, trainPrograms } from '@/lib/programs';
import { useSaved } from '@/lib/saved';
import { gutter } from '@/lib/theme';
import { ownThings } from '@/lib/things';

/** Train: what they built, one workout for today (the coach's), then the programs. */
export default function Train() {
  const { data, error, refetch } = usePrograms();
  const { goal } = usePrefs();
  const router = useRouter();
  const saved = useSaved().data;
  const [picked, setPicked] = useState('');
  const [building, setBuilding] = useState(false);
  const all = data?.items ?? [];
  const own = ownThings(saved, all);
  const several = all.length > 4 && all.some((p) => p.goal_key);
  const programs = trainPrograms(all, goal, several ? picked : '');
  const screen = useWindowDimensions().width;
  // Two beside each other on an iPad; on a phone a little narrower than the page.
  const half = screen >= 700 ? Math.floor((screen - gutter * 2 - 12) / 2) : undefined;
  return (
    <>
      <Page
        bottom={useTabBarSpace()}
        top={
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
        }
      >
        {own.length ? (
          <View style={{ gap: 10 }}>
            <Heading
              title="Your Own"
              text="What you built."
              more="See all"
              onMore={() => router.push({ pathname: '/mine', params: { tab: 'own' } })}
            />
            <Rail>
              {own.slice(0, 10).map((t) => (
                <OwnTile key={t.key} of={t} />
              ))}
            </Rail>
          </View>
        ) : null}
        <CoachRail title="Workouts" text="One day, ready to start." />
        {!data ? <Waiting error={error} retry={refetch} /> : null}
        {data && !data.items.length ? (
          <Empty title="None yet" text="Programs are on their way. Sessions on Home work today." />
        ) : null}
        {all.length ? (
          <View style={{ gap: 12, paddingTop: 6 }}>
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
            <View
              style={
                half
                  ? { flexDirection: 'row', flexWrap: 'wrap', gap: 12 }
                  : { gap: 12, paddingHorizontal: 9 }
              }
            >
              {programs.map((p) => (
                <View key={p.slug} style={{ width: half }}>
                  <ProgramPoster p={p} />
                </View>
              ))}
            </View>
          </View>
        ) : null}
      </Page>
      <BuildSheet open={building} onClose={() => setBuilding(false)} />
    </>
  );
}
