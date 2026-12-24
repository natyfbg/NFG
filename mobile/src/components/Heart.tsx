import { useHeart } from '@/lib/saved';
import type { Exercise } from '@/lib/types';

import { IconButton } from './ui';

/** The heart at the top of an exercise or a program. */
export function Heart(props: { exercise: Exercise } | { program: string }) {
  const heart = useHeart(
    'program' in props
      ? { kind: 'programs', slug: props.program }
      : { kind: 'exercises', exercise: props.exercise },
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
