import { type Hearted, useHeart } from '@/lib/saved';
import { useTheme } from '@/lib/theme';
import type { Exercise, HeartedWorkout } from '@/lib/types';

import { IconButton, RoundButton } from './ui';

type What =
  { exercise: Exercise } | { program: string } | { recipe: string } | { workout: HeartedWorkout };

const hearted = (what: What): Hearted => {
  if ('exercise' in what) return { kind: 'exercises', exercise: what.exercise };
  if ('workout' in what) return { kind: 'workouts', workout: what.workout };
  return 'program' in what
    ? { kind: 'programs', slug: what.program }
    : { kind: 'recipes', slug: what.recipe };
};

/** The heart: at the top of an exercise, a program or a recipe, in a row of Favorites, and
    (`round`) beside Start. */
export function Heart(props: What & { round?: boolean }) {
  const { c } = useTheme();
  const heart = useHeart(hearted(props));
  if (!heart) return null;
  const Shown = props.round ? RoundButton : IconButton;
  return (
    <Shown
      icon={heart.on ? 'heart-fill' : 'heart'}
      label={heart.on ? 'In your favorites. Remove it' : 'Add to favorites'}
      size={21}
      color={heart.on ? c.heart : undefined}
      onPress={heart.flip}
    />
  );
}
