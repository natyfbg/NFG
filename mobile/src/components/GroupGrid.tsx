import { useState } from 'react';
import { Pressable, useWindowDimensions, View, ViewStyle } from 'react-native';
import Svg, { Path } from 'react-native-svg';

import { GROUPS } from '@/art/mixer';
import { MOVES } from '@/art/moves';
import { SPLIT_MUSCLES } from '@/lib/figure';
import { radius, useTheme, vivid, wash } from '@/lib/theme';
import type { Library } from '@/lib/types';

import { BodyFigure } from './BodyFigure';
import { Button, T } from './ui';

/** The ones to see first, like on the website; the rest are behind "Show all". */
const FIRST = ['chest', 'back', 'shoulders', 'quads', 'glutes', 'core'];
const ART = new Map(GROUPS.map((g) => [g.key, g]));

/** The muscle groups as the website shows them: a card each, in the muscle's colour. */
export function GroupGrid(props: { groups: Library['groups']; onPick: (key: string) => void }) {
  const theme = useTheme();
  const [all, setAll] = useState(false);
  const size = useWindowDimensions().width < 360 ? 68 : 90; // clear of the count
  const place = (key: string) => (FIRST.includes(key) ? FIRST.indexOf(key) : FIRST.length);
  const groups = props.groups.filter((g) => g.count).sort((a, b) => place(a.key) - place(b.key));
  return (
    <View style={{ gap: 12, paddingBottom: 4 }}>
      <T kind="heading">Muscle groups</T>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>
        {groups.slice(0, all ? undefined : FIRST.length).map((g) => {
          const art = ART.get(g.key);
          const color = art?.color ?? g.color ?? '#6D4C9F';
          const muscles = art?.muscles.length ? art.muscles : SPLIT_MUSCLES['full-body'].main;
          return (
            <Pressable
              key={g.key}
              accessibilityRole="button"
              accessibilityLabel={`${g.label}, ${g.count} exercises`}
              onPress={() => props.onPick(g.key)}
              style={({ pressed }) => [
                card,
                { backgroundColor: wash(color, theme) },
                pressed && { opacity: 0.75 },
              ]}
            >
              <View
                style={[picture, { width: size, height: size }, MOVES[g.key] && { right: 2 }]}
                pointerEvents="none"
              >
                {MOVES[g.key] ? (
                  <Svg width={size} height={size} viewBox={MOVES[g.key].box}>
                    {MOVES[g.key].paths.map((p, i) => (
                      <Path
                        key={i}
                        d={p.d}
                        fill={vivid(p.fill ?? color, theme.dark)}
                        fillOpacity={p.o}
                        fillRule="evenodd"
                      />
                    ))}
                  </Svg>
                ) : (
                  <BodyFigure
                    primary={g.key === 'full_body' ? muscles : muscles.slice(0, 4)}
                    view={g.key === 'triceps' ? 'mb' : undefined}
                    color={color}
                    width={size}
                  />
                )}
              </View>
              <T kind="strong">{g.label}</T>
              <T kind="small" muted>
                {g.count} exercises
              </T>
            </Pressable>
          );
        })}
      </View>
      {groups.length > FIRST.length ? (
        <Button
          title={all ? 'Show fewer' : `Show all ${groups.length} muscle groups`}
          kind="line"
          small
          onPress={() => setAll(!all)}
        />
      ) : null}
      <T kind="heading" style={{ paddingTop: 8 }}>
        All exercises
      </T>
    </View>
  );
}

const card: ViewStyle = {
  flexGrow: 1,
  flexBasis: '46%',
  maxWidth: '50%',
  height: 100,
  padding: 14,
  borderRadius: radius.md,
  overflow: 'hidden',
};
const picture: ViewStyle = {
  position: 'absolute',
  right: -18,
  bottom: 0,
};
