import { memo, useEffect, useMemo } from 'react';
import Animated, {
  SharedValue,
  useAnimatedProps,
  useFrameCallback,
  useSharedValue,
} from 'react-native-reanimated';
import Svg, { Path } from 'react-native-svg';

import { CLEAR, develop, type Film, type Mix, mix, outline, progress } from '@/lib/moving';
import { blend, useTheme, vivid } from '@/lib/theme';
import type { Moving } from '@/lib/types';

const AnimatedPath = Animated.createAnimatedComponent(Path);
/** Pictures a second: enough for these movements, and easy on the phone. */
const RATE = 30;

type Props = {
  moving: Moving;
  /** The muscles that work. */
  color: string;
  /** What it stands on (an opaque colour). */
  background: string;
  playing: boolean;
  width: number;
  height: number;
};

/** Someone doing an exercise, start to finish and back. The website plays the same files;
    here the phone works the shapes out itself, off the JavaScript thread. */
export const MovingPicture = memo(function MovingPicture(props: Props) {
  const { moving, color, background, playing, width, height } = props;
  const { dark } = useTheme();
  const film = useMemo(() => develop(moving), [moving]);
  const { round, seconds, still } = film;
  const count = film.frames.length;
  const time = useSharedValue(0);
  const spot = useSharedValue(mix(round, count, still));

  const clock = useFrameCallback((frame) => {
    const before = time.get();
    const now = before + Math.min(100, frame.timeSincePreviousFrame ?? 0) / 1000;
    time.set(now);
    if (Math.floor(now * RATE) !== Math.floor(before * RATE)) {
      spot.set(mix(round, count, progress(round, seconds, now)));
    }
  }, false);
  useEffect(() => {
    clock.setActive(playing);
    return () => clock.setActive(false);
  }, [clock, playing]);

  const fills = useMemo(
    () => moving.paints.map(([hex, o]) => blend(vivid(hex || color, dark), background, o)),
    [moving, color, background, dark],
  );
  return (
    <Svg width={width} height={height} viewBox={`0 0 ${moving.size[0]} ${moving.size[1]}`}>
      {film.layers.map((layer, i) => (
        <Layer
          key={i}
          film={film}
          shapes={layer.shapes}
          spot={spot}
          fill={layer.paint === CLEAR ? background : fills[layer.paint]}
          clear={layer.paint === CLEAR ? moving.halo : 0}
        />
      ))}
    </Svg>
  );
});

function Layer(props: {
  film: Film;
  shapes: number[][];
  spot: SharedValue<Mix>;
  fill: string;
  clear: number;
}) {
  const { shapes, spot, fill, clear } = props;
  const { frames, starts } = props.film;
  const moving = useAnimatedProps(() => {
    const now = spot.get();
    return { d: outline(frames, starts, shapes[now.near], now) };
  });
  return (
    <AnimatedPath
      animatedProps={moving}
      fill={fill}
      {...(clear ? { stroke: fill, strokeWidth: clear, strokeLinejoin: 'round' } : null)}
    />
  );
}
