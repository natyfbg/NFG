import { View } from 'react-native';

import { useTheme } from '@/lib/theme';

export function ProgressBar({ percent, color }: { percent: number; color?: string }) {
  const { c } = useTheme();
  const width = Math.max(0, Math.min(100, percent));
  return (
    <View style={{ height: 6, borderRadius: 3, backgroundColor: c.inset, overflow: 'hidden' }}>
      <View
        style={{ height: 6, borderRadius: 3, width: `${width}%`, backgroundColor: color ?? c.gold }}
      />
    </View>
  );
}
