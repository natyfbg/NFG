import { Stack, useLocalSearchParams, useRouter } from 'expo-router';
import { View } from 'react-native';

import { ExerciseRow } from '@/components/ExerciseRow';
import { StartWorkout } from '@/components/StartWorkout';
import { Button, Empty, Page, T, Waiting } from '@/components/ui';
import { WorkoutEditor } from '@/components/WorkoutEditor';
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
      <Stack.Screen
        options={{
          title: '',
          headerRight: () => (
            <Button
              title="Edit"
              icon="pencil"
              kind="quiet"
              small
              onPress={() => setEditing(true)}
            />
          ),
        }}
      />
      <Page
        footer={
          count ? (
            <StartWorkout from={{ from: 'saved', id }} trainKey={workout.train_key} />
          ) : undefined
        }
      >
        <View style={{ gap: 4 }}>
          <T kind="title" accessibilityRole="header">
            {workout.title}
          </T>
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
        {count ? (
          <View style={{ gap: 8 }}>
            {workout.items.map((item) => (
              <ExerciseRow
                key={item.key}
                item={item}
                color={c.muted}
                extra={item.rest ? `rest ${item.rest}` : ''}
              />
            ))}
          </View>
        ) : (
          <Empty title="Nothing in it yet" text="Add the exercises you want, in your order.">
            <Button title="Add exercises" small onPress={() => setEditing(true)} />
          </Empty>
        )}
      </Page>
    </>
  );
}
