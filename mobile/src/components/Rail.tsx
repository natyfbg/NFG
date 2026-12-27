import { ReactNode } from 'react';
import { Pressable, ScrollView, View } from 'react-native';

import { gutter } from '@/lib/theme';

import { OwnSwipe } from './SwipeBack';
import { T } from './ui';

/** A heading, with where the rest of it is at the end of the line. */
export function Heading(props: {
  title: string;
  text?: string;
  more?: string;
  onMore?: () => void;
}) {
  return (
    <View>
      <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 12 }}>
        <T kind="heading" accessibilityRole="header" style={{ flex: 1 }}>
          {props.title}
        </T>
        {props.more ? (
          <Pressable
            accessibilityRole="link"
            accessibilityLabel={`${props.more}: ${props.title}`}
            onPress={props.onMore}
            hitSlop={12}
            style={({ pressed }) => pressed && { opacity: 0.6 }}
          >
            <T kind="label" style={{ textDecorationLine: 'underline' }}>
              {props.more}
            </T>
          </Pressable>
        ) : null}
      </View>
      {props.text ? (
        <T kind="small" muted>
          {props.text}
        </T>
      ) : null}
    </View>
  );
}

/** Cards on one line that scrolls sideways, to both edges of the screen. */
export const Rail = ({ children }: { children: ReactNode }) => <Row gap={12}>{children}</Row>;

/** The same for chips. Swiping on it never turns the page. */
export function Row({ children, gap = 8 }: { children: ReactNode; gap?: number }) {
  return (
    <OwnSwipe>
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        style={{ marginHorizontal: -gutter, flexGrow: 0 }}
        contentContainerStyle={{ gap, paddingHorizontal: gutter, paddingVertical: 2 }}
      >
        {children}
      </ScrollView>
    </OwnSwipe>
  );
}
