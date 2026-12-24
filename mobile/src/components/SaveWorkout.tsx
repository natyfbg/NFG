import { useRouter } from 'expo-router';
import { Alert } from 'react-native';

import { type SaveFrom, useSaved, useSaveWorkout } from '@/lib/saved';

import { Button } from './ui';

/** "Save" at the top of a workout: a copy goes to My workouts, theirs to change. Give it a
    `key` that changes with `from`, or it goes on saying "Saved". */
export function SaveWorkout({ from }: { from: SaveFrom }) {
  const router = useRouter();
  const save = useSaveWorkout();
  const { data } = useSaved(); // an older server has no such list: no button then
  const made = save.data;
  if (!data) return null;
  return (
    <Button
      title={made ? 'Saved' : 'Save'}
      label={made ? 'Saved. Open it in My workouts' : 'Save to My workouts'}
      icon={made ? 'check-lg' : 'journal-check'}
      kind="quiet"
      small
      busy={save.isPending}
      onPress={() =>
        made
          ? router.push({ pathname: '/mine/[id]', params: { id: made.id } })
          : save.mutate(
              { copy: from },
              { onError: (error) => Alert.alert('That didn’t save', error.message) },
            )
      }
    />
  );
}
