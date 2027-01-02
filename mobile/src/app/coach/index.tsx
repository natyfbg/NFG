import { useState } from 'react';
import { useWindowDimensions, View } from 'react-native';

import { CoachPoster } from '@/components/Poster';
import { Row } from '@/components/Rail';
import { Chip, Empty, Page, T, Title, Waiting } from '@/components/ui';
import { useCoach } from '@/lib/coach';
import { gutter } from '@/lib/theme';

const GAP = 10;

/** Every one of the coach's workouts, or one kind of day. */
export default function CoachWorkouts() {
  const { data, error, refetch } = useCoach();
  const [picked, setPicked] = useState('');
  const room = useWindowDimensions().width - gutter * 2;
  const across = Math.max(2, Math.floor((room + GAP) / 230));
  const width = Math.floor((room - GAP * (across - 1)) / across);
  const all = data?.items ?? [];
  const days = [...new Map(all.filter((w) => w.day_key).map((w) => [w.day_key, w.day]))];
  const shown = all.filter((w) => !picked || w.day_key === picked);
  return (
    <Page
      top={
        <View style={{ gap: 6 }}>
          <Title>Coach’s workouts</Title>
          <T muted>One day, ready to start.</T>
        </View>
      }
    >
      {!data ? <Waiting error={error} retry={refetch} /> : null}
      {data && !all.length ? (
        <Empty title="None yet" text="The first one is on its way. Sessions on Home work today." />
      ) : null}
      {days.length > 1 ? (
        <Row>
          <Chip label="All" on={!picked} onPress={() => setPicked('')} />
          {days.map(([key, label]) => (
            <Chip key={key} label={label} on={key === picked} onPress={() => setPicked(key)} />
          ))}
        </Row>
      ) : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: GAP }}>
        {shown.map((w) => (
          <CoachPoster short key={w.slug} w={w} width={width} />
        ))}
      </View>
    </Page>
  );
}
