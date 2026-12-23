import AsyncStorage from '@react-native-async-storage/async-storage';
import { useEffect, useState } from 'react';
import { Linking, Pressable, View } from 'react-native';

import { alertsOnTime, alertsPossible, askOnTime, planRestAlert, turnOnAlerts } from '@/lib/alerts';
import { usePrefs } from '@/lib/prefs';
import { useTheme } from '@/lib/theme';
import type { Rest } from '@/lib/workout';

import { Button, Card, Segmented, Sheet, T } from './ui';

const ASKED = 'qiltsim.rest-alert-asked';

/** The two steps of turning it on: the phone's permission, then (Android) exact alarms,
    without which the alert can come minutes late. */
function useTurnOn(done?: () => void) {
  const { set } = usePrefs();
  const [step, setStep] = useState<'' | 'refused' | 'exact'>('');
  const start = async () => {
    if (!(await turnOnAlerts())) return setStep('refused');
    set({ restAlerts: true });
    done?.();
    if (!(await alertsOnTime())) setStep('exact');
  };
  const sheet = (
    <Sheet
      open={!!step}
      onClose={() => setStep('')}
      title={step === 'exact' ? 'One more thing' : 'Notifications are off'}
    >
      <T muted>
        {step === 'exact'
          ? 'Android can hold alerts back to save battery. Allow alarms for Qiltsim and they come right when rest ends.'
          : 'This phone doesn’t let Qiltsim send notifications. You can allow them in its settings.'}
      </T>
      <Button
        title={step === 'exact' ? 'Allow alarms' : 'Open settings'}
        onPress={() => {
          setStep('');
          void (step === 'exact' ? askOnTime() : Linking.openSettings());
        }}
      />
      <Button title="Not now" kind="line" onPress={() => setStep('')} />
    </Sheet>
  );
  return { start, sheet };
}

/** Under the rest timer, until they've said yes or no once. */
export function RestAlertOffer({ rest }: { rest: Rest }) {
  const { c } = useTheme();
  const { restAlerts } = usePrefs();
  const [asked, setAsked] = useState(true);
  useEffect(() => {
    AsyncStorage.getItem(ASKED).then(
      (v) => setAsked(!!v),
      () => {},
    );
  }, []);
  const answer = () => {
    setAsked(true);
    AsyncStorage.setItem(ASKED, '1').catch(() => {});
  };
  const { start, sheet } = useTurnOn(() => void planRestAlert(rest.endsAt));
  if (!alertsPossible) return null;
  return (
    <>
      {asked || restAlerts ? null : (
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 16, minHeight: 36 }}>
          <T kind="small" muted style={{ flex: 1 }}>
            Get an alert when the phone is locked?
          </T>
          <Pressable
            accessibilityRole="button"
            hitSlop={10}
            onPress={() => {
              answer();
              void start();
            }}
          >
            <T kind="label" color={c.goldText}>
              Turn on
            </T>
          </Pressable>
          <Pressable accessibilityRole="button" hitSlop={10} onPress={answer}>
            <T kind="label" muted>
              No
            </T>
          </Pressable>
        </View>
      )}
      {sheet}
    </>
  );
}

export function RestAlertSetting() {
  const { restAlerts, set } = usePrefs();
  const { start, sheet } = useTurnOn();
  if (!alertsPossible) return null;
  return (
    <Card style={{ gap: 8 }}>
      <T kind="label">Alert when rest ends</T>
      <Segmented
        label="Alert when rest ends"
        options={[
          ['off', 'Off'],
          ['on', 'On'],
        ]}
        value={restAlerts ? 'on' : 'off'}
        onChange={(v) => {
          if (v === 'on') void start();
          else {
            set({ restAlerts: false });
            void planRestAlert(null);
          }
        }}
      />
      <T kind="small" muted>
        For when the phone is locked or you’re in another app.
      </T>
      {sheet}
    </Card>
  );
}
