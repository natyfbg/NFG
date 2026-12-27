import { View } from 'react-native';

import { togetherText } from '@/lib/together';

import { T } from './ui';

/** The line over a superset or circuit, on a program day and in the logger. */
export function TogetherHead(props: { count: number; rounds: number; rest: string }) {
  const [name, how] = togetherText(props.count, props.rounds, props.rest);
  return (
    <View
      style={{
        flexDirection: 'row',
        flexWrap: 'wrap',
        alignItems: 'baseline',
        columnGap: 8,
        paddingTop: 4,
        paddingBottom: 8,
        paddingHorizontal: 2,
      }}
    >
      <T kind="strong">{name}</T>
      <T kind="small" muted>
        {how}
      </T>
    </View>
  );
}
