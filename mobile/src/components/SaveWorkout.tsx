import { useRouter } from 'expo-router';
import { Alert } from 'react-native';

import { type SaveFrom, useSaved, useSaveWorkout } from '@/lib/saved';

import { Button } from './ui';

/** "Save" on a workout: a copy goes to My Workouts, theirs to change. Give it a
    `key` that changes with `from`, or it goes on saying "Saved". */
export function SaveWorkout(props: { from: SaveFrom; title?: string; small?: boolean }) {
  const { from, title = 'Save', small } = props;
  const router = useRouter();
  const save = useSaveWorkout();
  const { data } = useSaved(); // an older server has no such list: no button then
  const made = save.data;
  if (!data) return null;
  return (
    <Button
      title={made ? (title === 'Save' ? 'Saved' : 'Open it') : title}
      label={made ? 'Saved. Open it in My Workouts' : 'Save a copy to My Workouts'}
      icon={made ? 'check-lg' : 'notebook'}
      kind="line"
      small={small}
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
