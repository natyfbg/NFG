import { View } from 'react-native';

import { HistoryList } from '@/components/HistoryList';
import { Title } from '@/components/ui';
import { gutter, useTheme } from '@/lib/theme';

/** Every finished workout, month by month. */
export default function History() {
  const { c } = useTheme();
  return (
    <View style={{ flex: 1, backgroundColor: c.bg }}>
      <View style={{ paddingHorizontal: gutter, paddingTop: 14 }}>
        <Title>Finished workouts</Title>
      </View>
      <HistoryList />
    </View>
  );
}
