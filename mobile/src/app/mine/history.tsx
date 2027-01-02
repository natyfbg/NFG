import { View } from 'react-native';

import { HistoryList } from '@/components/HistoryList';
import { Head } from '@/components/Top';
import { Title } from '@/components/ui';
import { useTheme } from '@/lib/theme';

/** Every finished workout, month by month. */
export default function History() {
  const { c } = useTheme();
  return (
    <View style={{ flex: 1, backgroundColor: c.bg }}>
      <Head>
        <Title>Finished workouts</Title>
      </Head>
      <HistoryList />
    </View>
  );
}
