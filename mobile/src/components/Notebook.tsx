import Svg, { Path, Rect } from 'react-native-svg';

import { ICONS } from '@/art/icons';

/** The notebook beside "My Workouts", with a paper cover in both themes. */
export function Notebook({ size }: { size: number }) {
  return (
    <Svg width={size} height={size} viewBox={ICONS.notebook.v} fill="#141413">
      <Rect x={5} y={2.6} width={14.8} height={18.8} rx={3.2} fill="#fff7e2" />
      {ICONS.notebook.p.map((p, i) => (
        <Path key={i} d={p.d} fillRule={p.e ? 'evenodd' : 'nonzero'} />
      ))}
    </Svg>
  );
}
