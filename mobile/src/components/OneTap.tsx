import { useMutation } from '@tanstack/react-query';
import {
  AppleAuthenticationButton,
  AppleAuthenticationButtonStyle,
  AppleAuthenticationButtonType,
} from 'expo-apple-authentication';
import { parse } from 'expo-linking';
import { useRouter } from 'expo-router';
import { Image, Platform, View } from 'react-native';

import { Icon } from '@/components/Icon';
import { Button, Card, T } from '@/components/ui';
import { useAuth } from '@/lib/auth';
import { LABEL, Name, open, useOffered } from '@/lib/signin';
import { useTheme } from '@/lib/theme';

const Mark = ({ name, color }: { name: Name; color?: string }) => {
  const { c } = useTheme();
  if (name === 'apple') return <Icon name="apple" size={18} color={color ?? c.text} />;
  return (
    <Image
      source={require('../../assets/google.png')}
      style={{ width: 18, height: 18 }}
      accessibilityIgnoresInvertColors
    />
  );
};

/** Asks Apple or Google, then goes to the screen that finishes it. */
function useTap() {
  const router = useRouter();
  return useMutation({
    mutationFn: open,
    onSuccess: (url, name) => {
      if (url) router.navigate({ pathname: `/${name}`, params: parse(url).queryParams ?? {} });
    },
  });
}

/** "Continue with Apple" and "Continue with Google", on the screens where someone signs in or
    joins. Nothing until the server offers them. */
export function OneTap({ or }: { or?: boolean }) {
  const { c, dark } = useTheme();
  const offered = useOffered();
  const tap = useTap();
  if (!offered.length) return null;
  const line = { flex: 1, height: 1, backgroundColor: c.border };
  return (
    <View style={{ gap: 12 }}>
      {offered.map((name) =>
        name === 'apple' && Platform.OS === 'ios' ? (
          // The system's own button: always right by Apple's rules, in the phone's language.
          <AppleAuthenticationButton
            key={name}
            buttonType={AppleAuthenticationButtonType.CONTINUE}
            buttonStyle={
              dark
                ? AppleAuthenticationButtonStyle.WHITE
                : AppleAuthenticationButtonStyle.WHITE_OUTLINE
            }
            cornerRadius={26}
            style={{ width: '100%', height: 52 }}
            onPress={() => {
              if (!tap.isPending) tap.mutate(name);
            }}
          />
        ) : (
          <Button
            key={name}
            title={`Continue with ${LABEL[name]}`}
            kind={name === 'apple' ? 'apple' : 'line'}
            mark={<Mark name={name} color={name === 'apple' ? '#000' : undefined} />}
            busy={tap.isPending && tap.variables === name}
            onPress={() => tap.mutate(name)}
          />
        ),
      )}
      {tap.error ? (
        <T kind="small" color={c.danger}>
          {tap.error.message}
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

/** On the account screen: which of them sign this member in, and connecting the others. */
export function ConnectedAccounts() {
  const { c } = useTheme();
  const { me, disconnect } = useAuth();
  const offered = useOffered();
  const tap = useTap();
  const off = useMutation({ mutationFn: disconnect });
  const names = (['apple', 'google'] as const).filter((n) => me?.[n] || offered.includes(n));
  if (me?.kind !== 'member' || !names.length) return null;
  const waysIn = [me.has_password, me.apple, me.google].filter(Boolean).length;
  const problem = tap.error ?? off.error;
  return (
    <Card style={{ paddingVertical: 4 }}>
      {names.map((name) => (
        <View
          key={name}
          style={{ flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 56 }}
        >
          <Mark name={name} />
          <View style={{ flex: 1 }}>
            <T kind="label">{me[name] ? `${LABEL[name]} is connected` : LABEL[name]}</T>
            <T kind="small" muted numberOfLines={1}>
              {me[name] || 'Sign in with one tap.'}
            </T>
          </View>
          {!me[name] ? (
            <Button
              small
              title="Connect"
              label={`Connect ${LABEL[name]}`}
              kind="line"
              busy={tap.isPending && tap.variables === name}
              onPress={() => tap.mutate(name)}
            />
          ) : waysIn > 1 ? (
            <Button
              small
              title="Disconnect"
              label={`Disconnect ${LABEL[name]}`}
              kind="quiet"
              busy={off.isPending && off.variables === name}
              onPress={() => off.mutate(name)}
            />
          ) : null}
        </View>
      ))}
      {problem ? (
        <T kind="small" color={c.danger} style={{ paddingBottom: 10 }}>
          {problem.message}
        </T>
      ) : null}
    </Card>
  );
}
