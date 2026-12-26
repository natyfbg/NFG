import { Image } from 'expo-image';
import { useRouter } from 'expo-router';
import { memo, useState } from 'react';
import { Pressable, useWindowDimensions, View } from 'react-native';

import { SITE } from '@/lib/api';
import { pictureOf } from '@/lib/picture';
import { radius, useTheme, wash } from '@/lib/theme';
import type { Exercise } from '@/lib/types';

import { BodyFigure } from './BodyFigure';
import { T } from './ui';

export type Carded = Pick<Exercise, 'slug' | 'name' | 'equipment' | 'group' | 'works'> & {
  level?: string;
  art?: string;
};

/** Someone doing the exercise: the website's own picture, kept on the phone once it's been
    seen. The muscles instead while there is none, or no signal to get it. */
export function ExercisePicture(props: {
  x: Carded;
  width: number;
  /** Beside a name in a list, instead of a card's tall one. */
  square?: boolean;
}) {
  const { x, width, square } = props;
  const theme = useTheme();
  const [missing, setMissing] = useState(false);
  const color = x.group?.color ?? '#6D4C9F';
  const height = square ? width : Math.round(width * 1.25);
  const { path, sketch } = pictureOf(x);
  return (
    <View
      style={{
        height,
        justifyContent: 'center',
        borderRadius: square ? radius.sm : radius.md,
        backgroundColor: wash(color, theme),
        overflow: 'hidden',
      }}
    >
      {missing ? (
        <BodyFigure {...x.works} color={color} width={width} />
      ) : (
        <View style={theme.dark && !sketch && { filter: 'brightness(1.28)' }}>
          <Image
            source={SITE + path}
            contentFit="contain"
            cachePolicy="memory-disk"
            onError={() => setMissing(true)}
            style={{ width, height }}
          />
        </View>
      )}
    </View>
  );
}

/** How wide a card on a sideways line is: two and a bit fit. */
export const useRailWidth = () => Math.min(useWindowDimensions().width * 0.42, 180);

/** An exercise as the website shows it: its picture, its name, what it takes. */
export const ExerciseCard = memo(function ExerciseCard(props: {
  x: Carded;
  width: number;
  /** Just the name, for a smaller card. */
  brief?: boolean;
}) {
  const { x, width, brief } = props;
  const router = useRouter();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={x.name}
      onPress={() => router.push({ pathname: '/exercise/[slug]', params: { slug: x.slug } })}
      style={({ pressed }) => ({ width, gap: 6, opacity: pressed ? 0.7 : 1 })}
    >
      <ExercisePicture x={x} width={width} />
      <View>
        <T kind={brief ? 'label' : 'strong'} numberOfLines={2}>
          {x.name}
        </T>
        {brief ? null : (
          <T kind="note" muted numberOfLines={2}>
            {[x.equipment, x.level].filter(Boolean).join(' · ')}
          </T>
        )}
      </View>
    </Pressable>
  );
});
