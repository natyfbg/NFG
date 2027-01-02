import { View } from 'react-native';

import { T } from '@/components/ui';
import { ratePassword } from '@/lib/password';
import { useTheme } from '@/lib/theme';

const FULL = ['12%', '33%', '66%', '100%'] as const;

/** Under a new password's box: how good it is while it's typed, like on the website. */
export function PasswordRating({
  password,
  username,
  email,
}: {
  password: string;
  username?: string;
  email?: string;
}) {
  const { c } = useTheme();
  const { level, text } = ratePassword(password, username, email);
  const color = [c.muted, c.danger, c.gold, c.success][level];
  return (
    <View style={{ gap: 6, marginTop: -6 }}>
      <View style={{ height: 4, borderRadius: 2, backgroundColor: c.inset, overflow: 'hidden' }}>
        {password.trim() ? (
          <View style={{ height: 4, width: FULL[level], backgroundColor: color }} />
        ) : null}
      </View>
      <T kind="small" muted accessibilityLiveRegion="polite">
        {text}
      </T>
    </View>
  );
}
