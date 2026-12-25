/* "Rest is over" as a notification, for when the phone is locked or in another app, and a
   weekly reminder to weigh in. Made on the phone itself (nothing is sent from a server).
   Both off until someone turns them on. */
import type * as Notifications from 'expo-notifications';
import { Platform } from 'react-native';

const CHANNEL = 'rest';
const WEEKLY = 'weigh-in';
/** In the morning, when a weight says the most. */
const HOUR = 8;
let kit: typeof Notifications | null = null;
let planned: string | null = null;
let turn = 0;

export const alertsPossible = Platform.OS !== 'web';

/** Loaded only when it's used: it asks nothing of people who never turn it on. */
function load(): typeof Notifications {
  if (!kit) {
    kit = require('expo-notifications') as typeof Notifications;
    kit.setNotificationHandler({
      handleNotification: async ({ request }) => {
        // With the app open, the rest bar and the buzz already say that rest is over.
        const show = request.identifier === WEEKLY;
        return {
          shouldShowBanner: show,
          shouldShowList: show,
          shouldPlaySound: false,
          shouldSetBadge: false,
        };
      },
    });
  }
  return kit;
}

/** Asks the phone for permission. False if it said no. */
export async function turnOnAlerts(): Promise<boolean> {
  if (!alertsPossible) return false;
  const n = load();
  if (Platform.OS === 'android') {
    await n.setNotificationChannelAsync(CHANNEL, {
      name: 'Rest timer',
      importance: n.AndroidImportance.HIGH,
      vibrationPattern: [0, 250, 150, 250],
    });
  }
  const { granted } = await n.requestPermissionsAsync();
  return granted;
}

/** Every week on this day (1 is Sunday), or never. False if the phone doesn't allow it. */
export async function planWeighIn(day: number | null): Promise<boolean> {
  if (!alertsPossible) return false;
  const n = load();
  await n.cancelScheduledNotificationAsync(WEEKLY).catch(() => {});
  if (!day) return true;
  if (Platform.OS === 'android') {
    await n.setNotificationChannelAsync(WEEKLY, {
      name: 'Weigh-in reminder',
      importance: n.AndroidImportance.DEFAULT,
    });
  }
  if (!(await n.requestPermissionsAsync()).granted) return false;
  await n.scheduleNotificationAsync({
    identifier: WEEKLY,
    content: {
      title: 'Time to weigh in',
      body: 'Once a week is enough to see where it’s going.',
      data: { open: 'weight' },
    },
    trigger: {
      type: n.SchedulableTriggerInputTypes.WEEKLY,
      weekday: day,
      hour: HOUR,
      minute: 0,
      channelId: WEEKLY,
    },
  });
  return true;
}

/** Calls back when someone taps the reminder, also when that tap started the app. */
export function whenReminderTapped(open: () => void): () => void {
  if (!alertsPossible) return () => {};
  try {
    const n = load();
    const tapped = (r: Notifications.NotificationResponse | null) => {
      if (r?.notification.request.identifier !== WEEKLY) return;
      n.clearLastNotificationResponse(); // not again the next time the app starts
      open();
    };
    tapped(n.getLastNotificationResponse());
    const sub = n.addNotificationResponseReceivedListener(tapped);
    return () => sub.remove();
  } catch {
    return () => {}; // this runs as the app starts: a reminder must never stop that
  }
}

/** Android may hold a notification back for minutes unless exact alarms are allowed. */
export async function alertsOnTime(): Promise<boolean> {
  if (Platform.OS !== 'android') return true;
  return (await load().getExactAlarmPermissionsAsync()).granted;
}

export async function askOnTime(): Promise<void> {
  if (Platform.OS === 'android') await load().requestExactAlarmPermissionsAsync();
}

/** Plan the alert for this moment, or none. Replaces the one planned before. */
export async function planRestAlert(endsAt: number | null): Promise<void> {
  if (!alertsPossible || (!kit && endsAt === null)) return;
  const mine = ++turn;
  try {
    const n = load();
    if (planned) await n.cancelScheduledNotificationAsync(planned);
    planned = null;
    if (endsAt === null || endsAt <= Date.now() || mine !== turn) return;
    const id = await n.scheduleNotificationAsync({
      content: { title: 'Rest is over', body: 'Time for your next set.', sound: true },
      trigger: {
        type: n.SchedulableTriggerInputTypes.DATE,
        date: endsAt,
        channelId: CHANNEL,
      },
    });
    if (mine === turn) planned = id;
    else await n.cancelScheduledNotificationAsync(id);
  } catch {
    // No alert is never worth a broken workout.
  }
}
