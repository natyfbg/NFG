import { useState } from 'react';
import { View } from 'react-native';

import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { Env, ENVS, Level, LEVELS, usePrefs } from '@/lib/prefs';

import { Button, Segmented, Sheet, T } from './ui';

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
        {labels ? <T kind="label">Where you train</T> : null}
        <Segmented
          label="Where you train"
          options={ENVS}
          value={env}
          onChange={(v) => change({ env: v })}
        />
      </View>
      <View style={{ gap: 6 }}>
        {labels ? <T kind="label">Your level</T> : null}
        <Segmented
          label="Your level"
          options={LEVELS}
          value={level}
          onChange={(v) => change({ level: v })}
        />
      </View>
    </View>
  );
}

/** "Intermediate · Gym": opens the choice where a screen has no room for it. */
export function SetupButton({ levelOnly }: { levelOnly?: boolean }) {
  const { level, env } = usePrefs();
  const [open, setOpen] = useState(false);
  const name = LEVELS.find(([k]) => k === level)?.[1] ?? '';
  const place = ENVS.find(([k]) => k === env)?.[1];
  return (
    <>
      <Button
        title={levelOnly ? name : `${name} · ${place}`}
        label={`Change level${levelOnly ? '' : ' and place'}: ${name}${levelOnly ? '' : `, ${place}`}`}
        kind="line"
        small
        opens
        onPress={() => setOpen(true)}
      />
      <Sheet
        open={open}
        onClose={() => setOpen(false)}
        title={levelOnly ? 'Your level' : 'Level and place'}
      >
        <Setup labels />
        <Button title="Done" onPress={() => setOpen(false)} style={{ marginTop: 4 }} />
      </Sheet>
    </>
  );
}
