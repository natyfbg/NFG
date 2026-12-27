import { useMutation } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { BodyFigure } from '@/components/BodyFigure';
import { GoogleButton } from '@/components/GoogleButton';
import { Icon } from '@/components/Icon';
import { Button, T } from '@/components/ui';
import { useAuth } from '@/lib/auth';
import { gutter, useTheme } from '@/lib/theme';

export default function Welcome() {
  const { c } = useTheme();
  const edge = useSafeAreaInsets();
  const router = useRouter();
  const { guest } = useAuth();
  const start = useMutation({ mutationFn: guest });
  return (
    <View
      style={{
        flex: 1,
        backgroundColor: c.bg,
        paddingTop: edge.top + 24,
        paddingBottom: edge.bottom + 20,
        paddingHorizontal: gutter + 4,
      }}
    >
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
        <View
          style={{
            width: 40,
            height: 40,
            borderRadius: 11,
            backgroundColor: c.gold,
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          <Icon name="mark" size={25} color={c.onGold} />
        </View>
        <T kind="heading">Qiltsim</T>
      </View>
      <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>
        <BodyFigure
          primary={['chest', 'front_delts', 'abs', 'quads', 'biceps']}
          view="mf"
          whole
          color={c.gold}
          width={190}
          height={374}
        />
      </View>
      <View style={{ gap: 12 }}>
        <T kind="title">Know what to do at the gym.</T>
        <T muted>
          Pick a session, swap what doesn’t suit you, and log every set. Free, with or without an
          account.
        </T>
        {start.error ? (
          <T kind="small" color={c.danger}>
            {start.error.message}
          </T>
        ) : null}
        <Button title="Start training" busy={start.isPending} onPress={() => start.mutate()} />
        <GoogleButton />
        <View style={{ flexDirection: 'row', gap: 10 }}>
          <Button
            title="Create account"
            kind="line"
            style={{ flexGrow: 1 }}
            onPress={() => router.push('/register')}
          />
          <Button
            title="Sign in"
            kind="line"
            style={{ flexGrow: 1 }}
            onPress={() => router.push('/sign-in')}
          />
        </View>
      </View>
    </View>
  );
}
