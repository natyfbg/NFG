import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { ExerciseRow, Rows } from '@/components/ExerciseRow';
import { PublishSheet } from '@/components/PublishSheet';
import { StartWorkout } from '@/components/StartWorkout';
import { Button, Empty, Page, T, Title, Waiting } from '@/components/ui';
import { WorkoutEditor } from '@/components/WorkoutEditor';
import { workoutColor } from '@/lib/daycolor';
import { shortDate } from '@/lib/dates';
import { localDay } from '@/lib/outbox';
import { useSaved } from '@/lib/saved';
import { useTheme } from '@/lib/theme';

/** One of their own workouts: to start, or to change. `new`: one that isn't there yet. */
export default function MyWorkout() {
  const { id, edit } = useLocalSearchParams<{ id: string; edit?: string }>();
  const { c } = useTheme();
  const router = useRouter();
  const { data, error, refetch, isFetching } = useSaved();
  const setEditing = (on: boolean) => router.setParams({ edit: on ? '1' : undefined });
  const workout = data?.workouts.find((w) => w.id === id);
  const [publishing, setPublishing] = useState(false);

  if (id === 'new') {
    return (
      <WorkoutEditor
        onDone={(made) => router.replace({ pathname: '/mine/[id]', params: { id: made } })}
      />
    );
  }
  if (!workout) {
    return (
      <Page>
        {data && !isFetching ? (
          <Empty title="It isn’t here any more" text="This workout was deleted.">
            <Button title="My workouts" small onPress={() => router.dismissTo('/mine')} />
          </Empty>
        ) : (
          <Waiting error={error} retry={refetch} />
        )}
      </Page>
    );
  }
  if (edit) return <WorkoutEditor workout={workout} onDone={() => setEditing(false)} />;

  const count = workout.items.length;
  const last = workout.last_done && shortDate(localDay(new Date(workout.last_done)));
  return (
    <>
      <Page
        footer={
          count ? (
            <StartWorkout from={{ from: 'saved', id }} trainKey={workout.train_key} />
          ) : undefined
        }
        color={workoutColor(workout.title, workout.items)}
        top={
          <View style={{ gap: 4 }}>
            <Title
              action={
                <Button
                  title="Edit"
                  icon="pencil"
                  kind="line"
                  small
                  onPress={() => setEditing(true)}
                />
              }
            >
              {workout.title}
            </Title>
            <T kind="label" muted>
              {[
                `${count} ${count === 1 ? 'exercise' : 'exercises'}`,
                workout.minutes ? `${workout.minutes} min` : '',
                last ? `last done ${last}` : '',
              ]
                .filter(Boolean)
                .join(' · ')}
            </T>
          </View>
        }
      >
        {count && workout.publish ? (
          <Button
            title={workout.publish.slug ? 'Published. Update it' : 'Publish for everyone'}
            icon="people"
            kind="line"
            onPress={() => setPublishing(true)}
          />
        ) : null}
        {count ? (
          <Rows>
            {workout.items.map((item, i) => (
              <ExerciseRow key={item.key} item={item} n={i + 1} first={!i} color={c.muted} />
            ))}
          </Rows>
        ) : (
          <Empty title="Nothing in it yet" text="Add the exercises you want, in your order.">
            <Button title="Add exercises" small onPress={() => setEditing(true)} />
          </Empty>
        )}
      </Page>
      {workout.publish ? (
        <PublishSheet
          key={workout.publish.slug}
          open={publishing}
          onClose={() => setPublishing(false)}
          id={id}
          title={workout.title}
          start={workout.publish}
        />
      ) : null}
    </>
  );
}
