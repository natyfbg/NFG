import { useRouter } from 'expo-router';
import { Pressable, View, ViewStyle } from 'react-native';

import { Colors, useStyles, useTheme, wash } from '@/lib/theme';

import { Icon } from './Icon';
import { Drawn } from './Poster';
import { Sheet, T } from './ui';

/** A little week, to show what a program is: Push, Pull, rest, Lower, Arms, rest, rest. */
const WEEK = ['#D63A2F', '#2F64A0', '', '#2E8A5F', '#A83E72', '', ''];

/** "Build" asks which of the two, as on the website. */
export function BuildSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  const s = useStyles(make);
  const theme = useTheme();
  const router = useRouter();
  const go = (to: () => void) => () => {
    onClose();
    to();
  };
  const choice = (color: string) => (state: { pressed: boolean }) => [
    s.choice,
    { backgroundColor: wash(color, theme) },
    state.pressed && { opacity: 0.85 },
  ];
  return (
    <Sheet open={open} onClose={onClose} title="What do you want to build?">
      <Pressable
        accessibilityRole="button"
        onPress={go(() => router.push({ pathname: '/mine/[id]', params: { id: 'new' } }))}
        style={choice('#D63A2F')}
      >
        <View style={{ flex: 1, gap: 4 }}>
          <T kind="big" style={name}>
            A workout
          </T>
          <T kind="small" muted>
            One day. Pick the exercises and start, or keep it for later.
          </T>
        </View>
        <Drawn
          path="/static/img/body/s/dumbbell-shoulder-press.webp"
          width={92}
          height={104}
          style={{ marginVertical: -8 }}
        />
      </Pressable>
      <Pressable
        accessibilityRole="button"
        onPress={go(() => router.push('/program/build'))}
        style={choice('#2F64A0')}
      >
        <View style={{ flex: 1, gap: 4 }}>
          <T kind="big" style={name}>
            A program
          </T>
          <T kind="small" muted>
            A week that repeats for 4, 8 or 12. Qiltsim plans the sets and weights.
          </T>
        </View>
        <View style={{ gap: 4 }}>
          {[0, 1, 2].map((row) => (
            <View key={row} style={{ flexDirection: 'row', gap: 3 }}>
              {WEEK.map((color, i) => (
                <View key={i} style={[s.box, color ? { backgroundColor: color } : s.rest]} />
              ))}
            </View>
          ))}
        </View>
      </Pressable>
      <Pressable
        accessibilityRole="button"
        onPress={go(() => router.push('/mix'))}
        style={({ pressed }) => [s.mix, pressed && { opacity: 0.6 }]}
      >
        <Icon name="shuffle" size={18} color={theme.c.text} />
        <T kind="strong" style={{ flex: 1 }}>
          No idea? Tap muscles and we build it
        </T>
        <Icon name="chevron-right" size={15} color={theme.c.muted} />
      </Pressable>
    </Sheet>
  );
}

const name = { fontSize: 23, lineHeight: 27 };

const make = (c: Colors) => ({
  choice: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    minHeight: 122,
    padding: 16,
    borderRadius: 20,
  } as ViewStyle,
  box: { width: 11, height: 20, borderRadius: 4 } as ViewStyle,
  rest: { borderWidth: 1, borderStyle: 'dashed', borderColor: c.muted } as ViewStyle,
  mix: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 48 } as ViewStyle,
});
