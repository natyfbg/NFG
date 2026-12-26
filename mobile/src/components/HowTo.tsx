import { useRef, useState } from 'react';
import { ScrollView, ScrollViewInstance, View, ViewStyle } from 'react-native';

import { Colors, legible, radius, useStyles, useTheme } from '@/lib/theme';
import type { ExerciseDetail, GuideCard } from '@/lib/types';

import { Icon } from './Icon';
import { OwnSwipe } from './SwipeBack';
import { IconButton, Segmented, Sheet, T } from './ui';

/** The website's "How to do it": a card to slide for the setup and for every step. */
export function HowTo({ cards, color }: { cards: GuideCard[]; color: string }) {
  const s = useStyles(make);
  const theme = useTheme();
  const { c } = theme;
  const [width, setWidth] = useState(0);
  const [at, setAt] = useState(0);
  const slider = useRef<ScrollViewInstance>(null);
  const strong = legible(color, theme);
  const go = (i: number) => slider.current?.scrollTo({ x: i * width, animated: true });

  return (
    <View style={s.panel}>
      <View onLayout={(e) => setWidth(e.nativeEvent.layout.width)}>
        <OwnSwipe>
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
        </OwnSwipe>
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

type Tab = 'steps' | 'cues' | 'mistakes' | 'safety';

/** All of it at once, behind the "?" on the picture. */
export function HowSheet(props: { data: ExerciseDetail; open: boolean; onClose: () => void }) {
  const { data } = props;
  const [tab, setTab] = useState<Tab>('steps');
  const all: [Tab, string, boolean][] = [
    ['steps', 'Steps', !!(data.setup.length || data.steps.length)],
    ['cues', 'Cues', !!data.cues.length],
    ['mistakes', 'Mistakes', !!data.mistakes.length],
    ['safety', 'Safety', !!data.safety.length],
  ];
  const tabs = all.filter(([, , has]) => has).map(([key, label]): [Tab, string] => [key, label]);
  return (
    <Sheet open={props.open} onClose={props.onClose} title={data.name}>
      <Segmented label="What to read" options={tabs} value={tab} onChange={setTab} />
      {tab === 'steps' ? (
        <>
          <Steps title="Set up" items={data.setup} />
          <Steps title="Do it" items={data.steps} numbered />
          {data.breathing ? <Steps title="Breathing" items={[data.breathing]} /> : null}
        </>
      ) : (
        <Steps items={data[tab]} />
      )}
    </Sheet>
  );
}

export function Steps(props: { title?: string; items: string[]; numbered?: boolean }) {
  const { title, items, numbered } = props;
  const { c } = useTheme();
  if (!items.length) return null;
  return (
    <View style={{ gap: 8 }}>
      {title ? <T kind="heading">{title}</T> : null}
      {items.map((text, i) => (
        <View key={i} style={{ flexDirection: 'row', gap: 12 }}>
          {numbered ? (
            <T kind="strong" color={c.goldText} style={{ width: 18, lineHeight: 24 }}>
              {i + 1}
            </T>
          ) : (
            <T muted>•</T>
          )}
          <T style={{ flex: 1 }}>{text}</T>
        </View>
      ))}
    </View>
  );
}

const make = (c: Colors) => ({
  panel: {
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
    overflow: 'hidden',
  } as ViewStyle,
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
