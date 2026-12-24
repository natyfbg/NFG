import { useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { Pressable, ScrollView, View } from 'react-native';

import { api } from '@/lib/api';
import { gutter, radius, useTheme, wash } from '@/lib/theme';
import type { Exercise, ExerciseDetail } from '@/lib/types';

import { BodyFigure } from './BodyFigure';
import { MovePicture } from './MovePicture';
import { T } from './ui';

type Picked = Exercise & Pick<ExerciseDetail, 'drawing'>;
const WIDE = 136;

/** The Coach's Picks, sideways, like on the website's Home. Nothing when there are none. */
export function Picks() {
  const theme = useTheme();
  const router = useRouter();
  const { data } = useQuery({
    queryKey: ['picks'],
    staleTime: 60 * 60 * 1000,
    queryFn: () => api<{ title: string; subtitle: string; items: Picked[] }>('/picks'),
  });
  if (!data?.items.length) return null;
  return (
    <View style={{ gap: 10 }}>
      <View>
        <T kind="heading">{data.title}</T>
        {data.subtitle ? (
          <T kind="small" muted>
            {data.subtitle}
          </T>
        ) : null}
      </View>
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        style={{ marginHorizontal: -gutter, flexGrow: 0 }}
        contentContainerStyle={{ gap: 12, paddingHorizontal: gutter }}
      >
        {data.items.map((x) => {
          const color = x.group?.color ?? '#6D4C9F';
          return (
            <Pressable
              key={x.slug}
              accessibilityRole="button"
              accessibilityLabel={x.name}
              onPress={() =>
                router.push({ pathname: '/exercise/[slug]', params: { slug: x.slug } })
              }
              style={({ pressed }) => ({ width: WIDE, gap: 6, opacity: pressed ? 0.7 : 1 })}
            >
              <View
                style={{
                  borderRadius: radius.md,
                  backgroundColor: wash(color, theme),
                  overflow: 'hidden',
                }}
              >
                {x.drawing ? (
                  <MovePicture drawing={x.drawing} color={color} width={WIDE} height={WIDE} />
                ) : (
                  <BodyFigure {...x.works} color={color} width={WIDE} />
                )}
              </View>
              <View>
                <T kind="strong" numberOfLines={2}>
                  {x.name}
                </T>
                <T kind="small" muted numberOfLines={1}>
                  {x.equipment}
                </T>
              </View>
            </Pressable>
          );
        })}
      </ScrollView>
    </View>
  );
}
