import { useRef, useState } from 'react';
import { Pressable, ScrollView, ScrollViewInstance, View } from 'react-native';

import { drawn, pickView } from '@/lib/figure';
import { MAP, radius, useTheme, vivid, wash } from '@/lib/theme';
import type { ExerciseDetail } from '@/lib/types';

import { BodyFigure } from './BodyFigure';
import { MovePicture } from './MovePicture';
import { T } from './ui';

const TALL = 400;
const NAMES = ['The exercise', 'Muscles worked'];

/** The website's viewer: someone doing the exercise, then the muscles it works. Swipe, or
    tap a bar. Without a drawing (an older server, an exercise made in Admin): the muscles. */
export function ExerciseViewer({ data, color }: { data: ExerciseDetail; color: string }) {
  const theme = useTheme();
  const { c } = theme;
  const [width, setWidth] = useState(0);
  const [at, setAt] = useState(0);
  const slider = useRef<ScrollViewInstance>(null);
  const frame = { borderRadius: radius.lg, backgroundColor: wash(color, theme) };
  if (!data.drawing) {
    return (
      <View style={[frame, { padding: 14 }]}>
        <Muscles data={data} />
      </View>
    );
  }
  return (
    <View
      style={[frame, { height: TALL, overflow: 'hidden' }]}
      onLayout={(e) => setWidth(e.nativeEvent.layout.width)}
    >
      <ScrollView
        ref={slider}
        horizontal
        pagingEnabled
        showsHorizontalScrollIndicator={false}
        scrollEventThrottle={32}
        onScroll={(e) => width && setAt(Math.round(e.nativeEvent.contentOffset.x / width))}
      >
        {/* Two children, not one with both: paging counts them. */}
        {width ? (
          <View
            accessible
            accessibilityRole="image"
            accessibilityLabel={data.name}
            style={{ width, alignItems: 'center', paddingTop: 22 }}
          >
            <MovePicture
              drawing={data.drawing}
              color={color}
              width={Math.min(width, (TALL - 26) * 0.8)}
              height={TALL - 26}
            />
          </View>
        ) : null}
        {width ? (
          <View style={{ width, height: TALL, justifyContent: 'center', paddingTop: 16 }}>
            <Muscles data={data} height={280} />
          </View>
        ) : null}
      </ScrollView>
      <View style={{ position: 'absolute', top: 0, left: 12, right: 12, flexDirection: 'row' }}>
        {NAMES.map((name, i) => (
          <Pressable
            key={name}
            accessibilityRole="button"
            accessibilityLabel={name}
            accessibilityState={{ selected: i === at }}
            onPress={() => slider.current?.scrollTo({ x: i * width, animated: true })}
            style={{ flex: 1, height: 30, justifyContent: 'center', paddingHorizontal: 2 }}
          >
            <View
              style={{
                height: 3,
                borderRadius: 2,
                backgroundColor: c.text,
                opacity: i === at ? 1 : 0.2,
              }}
            />
          </Pressable>
        ))}
      </View>
    </View>
  );
}

/** Front and back, the working muscles in one colour and the helping ones in another. */
function Muscles({ data, height = 240 }: { data: ExerciseDetail; height?: number }) {
  const { dark } = useTheme();
  const { works } = data;
  const female = pickView(drawn(works.primary), drawn(works.secondary)).startsWith('f');
  const sides = female ? (['ff', 'fb'] as const) : (['mf', 'mb'] as const);
  const { help } = MAP[dark ? 'dark' : 'light'];
  return (
    <>
      <View style={{ flexDirection: 'row', justifyContent: 'center', gap: 20 }}>
        {sides.map((view) => (
          <BodyFigure
            key={view}
            {...works}
            view={view}
            whole
            color={MAP.light.main}
            help={help}
            width={height / 2}
            height={height}
          />
        ))}
      </View>
      <View style={{ flexDirection: 'row', justifyContent: 'center', gap: 18, paddingTop: 10 }}>
        <Legend color={vivid(MAP.light.main, dark)} label="Works" />
        {works.secondary.length ? <Legend color={help} label="Helps" /> : null}
      </View>
    </>
  );
}

function Legend({ color, label }: { color: string; label: string }) {
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
      <View style={{ width: 10, height: 10, borderRadius: 5, backgroundColor: color }} />
      <T kind="label">{label}</T>
    </View>
  );
}
