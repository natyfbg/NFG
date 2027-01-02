import { Image } from 'expo-image';
import { useIsFocused } from 'expo-router';
import { useRef, useState } from 'react';
import { Pressable, ScrollView, ScrollViewInstance, View } from 'react-native';
import { useReducedMotion } from 'react-native-reanimated';

import { SITE } from '@/lib/api';
import { drawn, pickView } from '@/lib/figure';
import { pictureOf } from '@/lib/picture';
import { gutter, MAP, topColor, useTheme, vivid } from '@/lib/theme';
import type { ExerciseDetail } from '@/lib/types';

import { BodyFigure } from './BodyFigure';
import { Icon } from './Icon';
import { MovePicture } from './MovePicture';
import { MovingPicture } from './MovingPicture';
import { OwnSwipe } from './SwipeBack';
import { IconButton, T } from './ui';

const TALL = 400;

/** The website's viewer: someone doing the exercise, the same moving, then the muscles it
    works. Swipe, or tap a bar. Without a drawing (an exercise made in Admin): the muscles. */
export function ExerciseViewer(props: {
  data: ExerciseDetail;
  color: string;
  /** The "?" on it. */
  help: () => void;
}) {
  const { data, color } = props;
  const theme = useTheme();
  const { c } = theme;
  const [width, setWidth] = useState(0);
  const [at, setAt] = useState(0);
  const [playing, setPlaying] = useState(!useReducedMotion());
  const [missing, setMissing] = useState(false);
  const focused = useIsFocused();
  const slider = useRef<ScrollViewInstance>(null);
  // It lies on the page's color, edge to edge, with nothing around it.
  const background = topColor(color, theme);
  const frame = { marginHorizontal: -gutter, marginBottom: -18 };
  const size = { width: Math.min(width, (TALL - 26) * 0.8), height: TALL - 26 };
  const ask = (top: number) => (
    <View style={{ position: 'absolute', top, right: 8, borderRadius: 20, overflow: 'hidden' }}>
      <IconButton
        icon="question-lg"
        label={`How to do ${data.name}`}
        size={17}
        bg={c.surface}
        onPress={props.help}
      />
    </View>
  );
  if (!data.drawing) {
    return (
      <View style={[frame, { padding: 14 }]}>
        <Muscles data={data} />
        {ask(8)}
      </View>
    );
  }
  const { path, sketch } = pictureOf(data, data.art_big);
  const moves = !!data.moving;
  // The moving picture starts as the flat drawing: only a sketch goes before it.
  const still = sketch || !moves;
  const names = ['The exercise', moves && still && 'Watch it move', 'Muscles worked'].filter(
    (name) => typeof name === 'string',
  );
  const film = still ? 1 : 0;
  const show = (i: number) => slider.current?.scrollTo({ x: i * width, animated: true });
  const page = { width, alignItems: 'center', paddingTop: 22 } as const;
  return (
    <View
      style={[frame, { height: TALL, overflow: 'hidden' }]}
      onLayout={(e) => setWidth(e.nativeEvent.layout.width)}
    >
      <OwnSwipe>
        <ScrollView
          ref={slider}
          horizontal
          pagingEnabled
          showsHorizontalScrollIndicator={false}
          scrollEventThrottle={32}
          onScroll={(e) => width && setAt(Math.round(e.nativeEvent.contentOffset.x / width))}
        >
          {/* A child each, not one with all of them: paging counts them. */}
          {width && still ? (
            <View accessible accessibilityRole="image" accessibilityLabel={data.name} style={page}>
              {sketch && !missing ? (
                <Image
                  source={SITE + path}
                  contentFit="contain"
                  cachePolicy="memory-disk"
                  onError={() => setMissing(true)}
                  style={size}
                />
              ) : (
                <MovePicture {...size} drawing={data.drawing} color={color} />
              )}
            </View>
          ) : null}
          {width && data.moving ? (
            <View
              accessible
              accessibilityRole="image"
              accessibilityLabel={`${data.name}, moving`}
              style={page}
            >
              <MovingPicture
                {...size}
                moving={data.moving}
                color={color}
                background={background}
                playing={playing && focused && at === film}
              />
            </View>
          ) : null}
          {width ? (
            <View style={{ width, height: TALL, justifyContent: 'center', paddingTop: 16 }}>
              <Muscles data={data} height={280} />
            </View>
          ) : null}
        </ScrollView>
      </OwnSwipe>
      {moves && still && at === 0 ? (
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Watch it move"
          hitSlop={6}
          onPress={() => {
            setPlaying(true);
            show(film);
          }}
          style={({ pressed }) => ({
            position: 'absolute',
            left: 11,
            bottom: 11,
            flexDirection: 'row',
            alignItems: 'center',
            gap: 6,
            height: 34,
            paddingLeft: 10,
            paddingRight: 14,
            borderRadius: 17,
            backgroundColor: c.surface,
            opacity: pressed ? 0.7 : 0.92,
          })}
        >
          <Icon name="play-fill" size={15} color={c.text} />
          <T kind="label">Watch</T>
        </Pressable>
      ) : null}
      {moves && at === film ? (
        <View style={{ position: 'absolute', left: 0, bottom: 0 }}>
          <IconButton
            icon={playing ? 'pause-fill' : 'play-fill'}
            label={playing ? 'Pause the moving picture' : 'Play the moving picture'}
            size={18}
            color={c.muted}
            onPress={() => setPlaying(!playing)}
          />
        </View>
      ) : null}
      {ask(32)}
      <View style={{ position: 'absolute', top: 0, left: 12, right: 12, flexDirection: 'row' }}>
        {names.map((name, i) => (
          <Pressable
            key={name}
            accessibilityRole="button"
            accessibilityLabel={name}
            accessibilityState={{ selected: i === at }}
            onPress={() => show(i)}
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
