import { useRef, useState } from 'react';
import { Pressable, ScrollView, ScrollViewInstance, View, ViewStyle } from 'react-native';
import { useReducedMotion } from 'react-native-reanimated';

import { Colors, legible, radius, useStyles, useTheme, wash } from '@/lib/theme';
import type { Figure, GuideCard } from '@/lib/types';

import { FormFigure } from './FormFigure';
import { Icon } from './Icon';
import { IconButton, T } from './ui';

/** The website's "How to do it": a figure that moves, and a card to slide for every step. */
export function HowTo(props: { cards: GuideCard[]; figure: Figure; color: string }) {
  const { cards, figure, color } = props;
  const s = useStyles(make);
  const theme = useTheme();
  const { c } = theme;
  const [playing, setPlaying] = useState(!useReducedMotion());
  const [width, setWidth] = useState(0);
  const [at, setAt] = useState(0);
  const slider = useRef<ScrollViewInstance>(null);
  const strong = legible(color, theme);
  const go = (i: number) => slider.current?.scrollTo({ x: i * width, animated: true });

  return (
    <View style={s.panel}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={playing ? 'Pause the figure' : 'Play the figure'}
        onPress={() => setPlaying(!playing)}
        style={[s.pic, { backgroundColor: wash(color, theme) }]}
      >
        <FormFigure figure={figure} color={color} playing={playing} />
        <View style={s.pause}>
          <Icon name={playing ? 'pause-fill' : 'play-fill'} size={18} color={c.muted} />
        </View>
      </Pressable>
      <View style={s.side} onLayout={(e) => setWidth(e.nativeEvent.layout.width)}>
        <ScrollView
          ref={slider}
          horizontal
          pagingEnabled
          showsHorizontalScrollIndicator={false}
          scrollEventThrottle={32}
          onScroll={(e) => width && setAt(Math.round(e.nativeEvent.contentOffset.x / width))}
          style={{ flexGrow: 1 }}
        >
          {width
            ? cards.map((card, i) => (
                <View key={i} style={[s.card, { width }]}>
                  <T kind="label" color={strong}>
                    {card.title}
                  </T>
                  {card.lines.map((line) => (
                    <T key={line} style={{ lineHeight: 22 }}>
                      {line}
                    </T>
                  ))}
                  {card.tip ? (
                    <View style={{ flexDirection: 'row', gap: 6, paddingTop: 4 }}>
                      <Icon name="lightbulb" size={14} color={strong} />
                      <T kind="small" muted style={{ flex: 1 }}>
                        {card.tip}
                      </T>
                    </View>
                  ) : null}
                </View>
              ))
            : null}
        </ScrollView>
        <View style={s.nav}>
          <IconButton
            icon="chevron-left"
            label="Previous step"
            size={16}
            color={at ? c.text : c.border}
            onPress={() => go(Math.max(0, at - 1))}
          />
          <View
            style={{ flexDirection: 'row', gap: 5 }}
            accessibilityLabel={`${at + 1} of ${cards.length}`}
          >
            {cards.map((_, i) => (
              <View key={i} style={[s.dot, i === at && { width: 18, backgroundColor: strong }]} />
            ))}
          </View>
          <IconButton
            icon="chevron-right"
            label="Next step"
            size={16}
            color={at < cards.length - 1 ? c.text : c.border}
            onPress={() => go(Math.min(cards.length - 1, at + 1))}
          />
        </View>
      </View>
    </View>
  );
}

const make = (c: Colors) => ({
  panel: {
    flexDirection: 'row',
    minHeight: 200,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
    overflow: 'hidden',
  } as ViewStyle,
  pic: { width: '40%', paddingVertical: 10, paddingHorizontal: 5 } as ViewStyle,
  pause: { position: 'absolute', left: 10, bottom: 10 } as ViewStyle,
  side: { flex: 1, minWidth: 0 } as ViewStyle,
  card: { padding: 14, paddingBottom: 4, gap: 4 } as ViewStyle,
  nav: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 4,
    paddingBottom: 2,
  } as ViewStyle,
  dot: { width: 6, height: 6, borderRadius: 3, backgroundColor: c.borderStrong } as ViewStyle,
});
