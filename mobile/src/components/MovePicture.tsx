import Svg, { Path } from 'react-native-svg';

import { useTheme, vivid } from '@/lib/theme';
import type { Drawing } from '@/lib/types';

/** Someone doing an exercise, drawn like the muscle map (the website's tools/figures). */
export function MovePicture(props: {
  drawing: Drawing;
  color: string;
  width: number;
  height: number;
}) {
  const { dark } = useTheme();
  const { drawing, color, width, height } = props;
  return (
    <Svg width={width} height={height} viewBox={drawing.box}>
      {drawing.paths.map((p, i) => (
        <Path
          key={i}
          d={p.d}
          fill={vivid(p.fill ?? color, dark)}
          fillOpacity={p.o}
          fillRule="evenodd"
        />
      ))}
    </Svg>
  );
}
