import { useWindowDimensions, View } from 'react-native';
import Svg, { Circle } from 'react-native-svg';

import { thousands } from '@/lib/format';
import { MACRO, useTheme } from '@/lib/theme';
import type { Macros } from '@/lib/types';

import { T } from './ui';

export const MACRO_NAMES = [
  ['protein', 'Protein'],
  ['carbs', 'Carbs'],
  ['fat', 'Fat'],
] as const;

/** How much of a target is eaten, as a circle that fills up. */
function Ring(props: { size: number; line: number; part: number; color: string }) {
  const { c } = useTheme();
  const { size, line, color } = props;
  const r = (size - line) / 2;
  const round = 2 * Math.PI * r;
  const part = Math.max(0, Math.min(1, props.part));
  const circle = { cx: size / 2, cy: size / 2, r, strokeWidth: line, fill: 'none' };
  return (
    <Svg width={size} height={size}>
      <Circle {...circle} stroke={c.inset} />
      {part > 0.004 ? (
        <Circle
          {...circle}
          stroke={color}
          strokeLinecap={part < 1 ? 'round' : 'butt'}
          strokeDasharray={`${part * round} ${round}`}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      ) : null}
    </Svg>
  );
}

const middle = {
  position: 'absolute',
  left: 0,
  right: 0,
  top: 0,
  bottom: 0,
  alignItems: 'center',
  justifyContent: 'center',
} as const;

/** Today against the targets, like the website: calories, and a small ring for each macro. */
export function Rings({ totals, targets }: { totals: Macros; targets: Macros }) {
  const { c, dark } = useTheme();
  // Side by side from the usual phone up; under each other on the smallest.
  const narrow = useWindowDimensions().width < 372;
  const left = Math.round(targets.kcal - totals.kcal);
  const small = 64;
  return (
    <View
      style={{
        flexDirection: narrow ? 'column' : 'row',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 12,
      }}
    >
      <View
        accessible
        accessibilityLabel={`${thousands(totals.kcal)} of ${thousands(targets.kcal)} calories eaten, ${thousands(Math.abs(left))} ${left >= 0 ? 'left' : 'over'}`}
        style={{ alignItems: 'center', gap: 6 }}
      >
        <View>
          <Ring size={104} line={10} part={totals.kcal / (targets.kcal || 1)} color={c.ink} />
          <View style={middle}>
            <T maxFontSizeMultiplier={1.1} kind="heading" style={{ fontSize: 22, lineHeight: 26 }}>
              {thousands(totals.kcal)}
            </T>
            <T maxFontSizeMultiplier={1.1} kind="label" muted style={{ fontSize: 12 }}>
              of {thousands(targets.kcal)}
            </T>
          </View>
        </View>
        <T kind="label" color={left >= 0 ? c.text : c.danger}>
          {thousands(Math.abs(left))} kcal {left >= 0 ? 'left' : 'over'}
        </T>
      </View>
      <View style={{ flexDirection: 'row', gap: narrow ? 18 : 8 }}>
        {MACRO_NAMES.map(([k, label]) => (
          <View
            key={k}
            accessible
            accessibilityLabel={`${label}: ${Math.round(totals[k])} of ${targets[k]} grams`}
            style={{ alignItems: 'center', gap: 6 }}
          >
            <View>
              <Ring
                size={small}
                line={7}
                part={totals[k] / (targets[k] || 1)}
                color={MACRO[dark ? 'dark' : 'light'][k]}
              />
              <View style={middle}>
                <T
                  maxFontSizeMultiplier={1.1}
                  kind="label"
                  style={{ fontSize: 15, lineHeight: 17 }}
                >
                  {Math.round(totals[k])}
                </T>
                <T
                  maxFontSizeMultiplier={1.1}
                  kind="label"
                  muted
                  style={{ fontSize: 11, lineHeight: 13 }}
                >
                  /{targets[k]}
                </T>
              </View>
            </View>
            <MacroName name={k} label={label} />
          </View>
        ))}
      </View>
    </View>
  );
}

/** "● Protein": the dot carries the colour, the word stays readable. */
export function MacroName({
  name,
  label,
  small,
}: {
  name: keyof typeof MACRO.light;
  label: string;
  small?: boolean;
}) {
  const { dark } = useTheme();
  const color = MACRO[dark ? 'dark' : 'light'][name];
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: small ? 4 : 5 }}>
      <View style={{ width: 7, height: 7, borderRadius: 4, backgroundColor: color }} />
      <T kind="label" muted numberOfLines={1} style={small && { fontSize: 12 }}>
        {label}
      </T>
    </View>
  );
}
