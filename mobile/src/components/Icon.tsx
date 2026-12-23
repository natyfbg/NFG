import Svg, { Path } from 'react-native-svg';

import { IconName, ICONS } from '@/art/icons';

type Props = { name: IconName; size?: number; color: string };

/** One of the website's icons (scripts/make_art.py copies them over). */
export function Icon({ name, size = 20, color }: Props) {
  const icon = ICONS[name];
  return (
    <Svg width={size} height={size} viewBox={icon.v} fill={color} style={{ flexShrink: 0 }}>
      {icon.p.map((p, i) => (
        <Path key={i} d={p.d} fillRule={p.e ? 'evenodd' : 'nonzero'} />
      ))}
    </Svg>
  );
}
