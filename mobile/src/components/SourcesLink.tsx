import { useRouter } from 'expo-router';

import { useTheme } from '@/lib/theme';

import { T } from './ui';

/** Next to numbers people act on: what they're based on. */
export function SourcesLink({ title = 'Where the numbers come from' }: { title?: string }) {
  const { c } = useTheme();
  const router = useRouter();
  return (
    <T
      kind="small"
      color={c.goldText}
      accessibilityRole="link"
      suppressHighlighting
      onPress={() => router.push('/sources')}
      style={{ textDecorationLine: 'underline' }}
    >
      {title}
    </T>
  );
}
