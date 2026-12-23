import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { Env, ENVS, Level, LEVELS, usePrefs } from '@/lib/prefs';

import { Segmented, T } from './ui';
import { View } from 'react-native';

/** Your level and where you train. Saved on the phone, and to the account for members. */
export function useSetup() {
  const { level, env, set } = usePrefs();
  const { me } = useAuth();
  const change = (next: { level?: Level; env?: Env }) => {
    set(next);
    if (me?.kind === 'member') api('/me/profile', { body: next }).catch(() => {});
  };
  return { level, env, change };
}

export function Setup({ labels }: { labels?: boolean }) {
  const { level, env, change } = useSetup();
  return (
    <View style={{ gap: labels ? 16 : 8 }}>
      <View style={{ gap: 6 }}>
        {labels ? <T kind="label">Your level</T> : null}
        <Segmented
          label="Your level"
          options={LEVELS}
          value={level}
          onChange={(v) => change({ level: v })}
        />
      </View>
      <View style={{ gap: 6 }}>
        {labels ? <T kind="label">Where you train</T> : null}
        <Segmented
          label="Where you train"
          options={ENVS}
          value={env}
          onChange={(v) => change({ env: v })}
        />
      </View>
    </View>
  );
}
