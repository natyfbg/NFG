import { useHeart } from '@/lib/saved';
import type { Exercise } from '@/lib/types';

import { IconButton } from './ui';

/** The heart at the top of an exercise, a program or a recipe. */
export function Heart(props: { exercise: Exercise } | { program: string } | { recipe: string }) {
  const heart = useHeart(
    'exercise' in props
      ? { kind: 'exercises', exercise: props.exercise }
      : 'program' in props
        ? { kind: 'programs', slug: props.program }
        : { kind: 'recipes', slug: props.recipe },
  );
  if (!heart) return null;
  return (
    <IconButton
      icon={heart.on ? 'heart-fill' : 'heart'}
      label={heart.on ? 'Saved. Remove from saved' : 'Save'}
      size={21}
      onPress={heart.flip}
    />
  );
}
