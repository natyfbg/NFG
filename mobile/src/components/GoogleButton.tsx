import { useMutation } from '@tanstack/react-query';
import { parse } from 'expo-linking';
import { useRouter } from 'expo-router';
import { Image, View } from 'react-native';

import { Button, T } from '@/components/ui';
import { openGoogle, useGoogleOffered } from '@/lib/google';
import { useTheme } from '@/lib/theme';

export const GoogleMark = () => (
  <Image
    source={require('../../assets/google.png')}
    style={{ width: 18, height: 18 }}
    accessibilityIgnoresInvertColors
  />
);

/** "Continue with Google", on the screens where someone signs in or joins. Nothing until the
    server offers it. */
export function GoogleButton({ or, title }: { or?: boolean; title?: string }) {
  const { c } = useTheme();
  const router = useRouter();
  const offered = useGoogleOffered();
  const go = useMutation({
    mutationFn: openGoogle,
    onSuccess: (url) => {
      if (url) router.navigate({ pathname: '/google', params: parse(url).queryParams ?? {} });
    },
  });
  if (!offered) return null;
  const line = { flex: 1, height: 1, backgroundColor: c.border };
  return (
    <View style={{ gap: 12 }}>
      <Button
        title={title ?? 'Continue with Google'}
        kind="line"
        mark={<GoogleMark />}
        busy={go.isPending}
        onPress={() => go.mutate()}
      />
      {go.error ? (
        <T kind="small" color={c.danger}>
          {go.error.message}
        </T>
      ) : null}
      {or ? (
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
          <View style={line} />
          <T kind="note" muted>
            or
          </T>
          <View style={line} />
        </View>
      ) : null}
    </View>
  );
}
