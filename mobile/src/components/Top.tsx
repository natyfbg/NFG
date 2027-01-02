/* The color at the top of a page, as on the website: the bar, the page's name and what
   belongs to it share one color, and the page under it is plain. Gold, or the color of what
   the page is about (a muscle, a day, a meal). The bar itself lies over every page and is
   see-through (TopBar.tsx); each page draws the color behind it, so it comes and goes with
   the page. */
import { ReactNode } from 'react';
import { StyleProp, View, ViewStyle } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { gutter, topColor, useTheme } from '@/lib/theme';

const BAR = 56;
/** How much of the first card lies on the color, where one does. */
const OVER = 58;

/** How tall the bar is, with the phone's own line above it. */
export const useBar = () => useSafeAreaInsets().top + BAR;

/** What's behind the bar: the page's color, or plain with a line once that has scrolled
    away, so a long page stays calm. */
export function Strip({ color }: { color?: string }) {
  const { c } = useTheme();
  return (
    <View
      style={{
        height: useBar(),
        backgroundColor: color ?? c.bg,
        borderBottomWidth: 1,
        borderBottomColor: color ?? c.border,
      }}
    />
  );
}

/** The rest of the color under the bar, round at the bottom. */
export function Colored(props: {
  color: string;
  children: ReactNode;
  /** The next card lies half on it: the page has to move up by the same (`lift`). */
  over?: boolean;
  /** Straight at the bottom: more of it follows. */
  square?: boolean;
  onTall?: (height: number) => void;
  style?: StyleProp<ViewStyle>;
}) {
  const { color, over, onTall } = props;
  return (
    <View
      onLayout={onTall && ((e) => onTall(e.nativeEvent.layout.height))}
      style={[
        {
          gap: 12,
          paddingHorizontal: gutter,
          paddingTop: 6,
          paddingBottom: over ? OVER + 16 : 18,
          borderBottomLeftRadius: props.square ? 0 : 30,
          borderBottomRightRadius: props.square ? 0 : 30,
          backgroundColor: color,
        },
        props.style,
      ]}
    >
      {/* Pulling an iPhone's page down shows more of it, not a gap. */}
      <View style={[above, { backgroundColor: color }]} />
      {props.children}
    </View>
  );
}

/** For a page whose head stays where it is: on the color, or plain once a list has moved
    under it (`past`). */
export function Head(props: {
  color?: string;
  past?: boolean;
  children: ReactNode;
  style?: StyleProp<ViewStyle>;
}) {
  const theme = useTheme();
  const color = topColor(props.color, theme);
  const { c } = theme;
  const line = { borderBottomWidth: 1, borderBottomColor: c.border };
  return (
    <>
      <Strip color={props.past ? c.bg : color} />
      <Colored
        color={props.past ? c.bg : color}
        square={props.past}
        style={[props.style, props.past && line]}
      >
        {props.children}
      </Colored>
    </>
  );
}

const above = { position: 'absolute', left: 0, right: 0, top: -900, height: 901 } as const;
export const lift = (over?: boolean) => (over ? -OVER : 20);
