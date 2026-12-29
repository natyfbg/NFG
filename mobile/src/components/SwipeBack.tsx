/* A right-swipe anywhere on a page takes one step back, as on the website: the page follows
   the finger, and letting go past a quarter of the screen (or a quick flick) goes. */
import { useRouter } from 'expo-router';
import { createContext, ReactNode, useContext } from 'react';
import { useWindowDimensions, View } from 'react-native';
import { Gesture, GestureDetector } from 'react-native-gesture-handler';
import Animated, {
  type SharedValue,
  useAnimatedStyle,
  useReducedMotion,
  useSharedValue,
  withTiming,
} from 'react-native-reanimated';
import { scheduleOnRN } from 'react-native-worklets';

const FAR = 0.25;
const FLICK = 500;
/** A share of the screen's width, as on a phone: an iPad doesn't ask for a longer swipe. */
export const reach = (width: number, share: number) => Math.min(width, 430) * share;
/** When a finger is swiping, not scrolling: this far across before it's gone this far down
    (points). Lists start to scroll after about 8, so anything slanted is theirs. */
export const SIDEWAYS = { across: 22, down: 11 };

/** True while a finger is on something with a sideways swipe of its own. */
export const Taken = createContext<SharedValue<boolean> | null>(null);

export function SwipeBack({ children }: { children: ReactNode }) {
  const router = useRouter();
  const { width } = useWindowDimensions();
  const far = reach(width, FAR);
  const still = useReducedMotion();
  const x = useSharedValue(0);
  const taken = useSharedValue(false);

  const back = () => {
    if (router.canGoBack()) router.back();
    else router.replace('/');
  };
  const swipe = Gesture.Pan()
    .activeOffsetX(SIDEWAYS.across)
    .failOffsetX(-12)
    .failOffsetY([-SIDEWAYS.down, SIDEWAYS.down])
    // The phone's own back swipe starts at the very edge.
    .hitSlop({ left: -10 })
    .onTouchesMove((_, state) => {
      if (taken.get()) state.fail();
    })
    .onUpdate((e) => {
      x.set(still ? 0 : Math.max(0, e.translationX) * 0.9);
    })
    .onEnd((e) => {
      const goes = e.translationX > far || (e.velocityX > FLICK && e.translationX > 30);
      if (goes) scheduleOnRN(back);
      x.set(withTiming(goes && !still ? width * 0.5 : 0, { duration: goes ? 120 : 200 }));
    })
    .onFinalize((_, done) => {
      if (!done) x.set(withTiming(0, { duration: 200 }));
    });
  const style = useAnimatedStyle(() => ({
    flex: 1,
    transform: [{ translateX: x.get() }],
    opacity: Math.max(0.55, 1 - x.get() / 500),
  }));

  return (
    <Taken.Provider value={taken}>
      <GestureDetector gesture={swipe}>
        <Animated.View style={style}>{children}</Animated.View>
      </GestureDetector>
    </Taken.Provider>
  );
}

/** Around what opens in a window of its own (a sheet, the exercise picker): the page under it
    can't be swiped from there, and Android doesn't hear gestures there. */
export const NoSwipe = ({ children }: { children: ReactNode }) => (
  <Taken.Provider value={null}>{children}</Taken.Provider>
);

/** Around whatever has a sideways swipe of its own (a list, a chart): a swipe that starts on it
    is never the page's. Without this a quick flick on a list could leave the page. */
export function OwnSwipe({ children }: { children: ReactNode }) {
  const taken = useContext(Taken);
  if (!taken) return children;
  // Only watches the finger; the list or chart under it works as always. When the list starts to
  // scroll, an iPhone and an iPad only say that the touch was cancelled: `onFinalize` never comes,
  // and without `onTouchesCancelled` no page could be swiped any more.
  const watch = Gesture.Manual()
    .onTouchesDown(() => taken.set(true))
    .onTouchesUp((e, state) => {
      if (!e.numberOfTouches) state.fail();
    })
    .onTouchesCancelled(() => taken.set(false))
    .onFinalize(() => taken.set(false));
  return (
    <GestureDetector gesture={watch}>
      <View collapsable={false}>{children}</View>
    </GestureDetector>
  );
}
