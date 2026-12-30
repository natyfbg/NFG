import { useRouter } from 'expo-router';
import { View, ViewStyle } from 'react-native';

import { Colors, useStyles, useTheme, wash } from '@/lib/theme';

import { Button, Card, T } from './ui';

/** A little week, to show what it is: Push, Pull, rest, Lower, Arms, rest, rest. */
const EXAMPLE = ['#D63A2F', '#2F64A0', '', '#2E8A5F', '#A83E72', '', ''];

/** First on Programs for someone who hasn't built one yet, as on the website. */
export function OwnCard() {
  const s = useStyles(make);
  const theme = useTheme();
  const router = useRouter();
  return (
    <Card style={{ gap: 12 }}>
      <View style={{ gap: 2 }}>
        <T kind="heading" accessibilityRole="header">
          Build your own
        </T>
        <T kind="small" muted>
          Pick a session for each day. Qiltsim plans the sets, the easy weeks and your weights.
        </T>
      </View>
      <View
        accessibilityElementsHidden
        importantForAccessibility="no-hide-descendants"
        style={s.week}
      >
        {EXAMPLE.map((color, i) => (
          <View key={i} style={s.day}>
            <T kind="label" muted style={{ fontSize: 12, lineHeight: 15 }}>
              {'MTWTFSS'[i]}
            </T>
            <View style={[s.box, color ? { backgroundColor: wash(color, theme) } : s.rest]} />
          </View>
        ))}
      </View>
      <Button title="Build a program" onPress={() => router.push('/program/build')} />
    </Card>
  );
}

const make = (c: Colors) => ({
  week: { flexDirection: 'row', maxWidth: 380 } as ViewStyle,
  day: { flex: 1, alignItems: 'center', gap: 5 } as ViewStyle,
  box: { width: 26, height: 26, borderRadius: 9 } as ViewStyle,
  rest: { borderWidth: 1.5, borderStyle: 'dashed', borderColor: c.borderStrong } as ViewStyle,
});
