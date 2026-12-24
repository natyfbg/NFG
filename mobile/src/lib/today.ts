import { useEffect, useState } from 'react';
import { AppState } from 'react-native';

import { localDay } from './outbox';

/** Today's date, also on a screen that was left open past midnight. */
export function useToday(): string {
  const [day, setDay] = useState(() => localDay(new Date()));
  useEffect(() => {
    const check = () => setDay(localDay(new Date()));
    const timer = setInterval(check, 30_000);
    const sub = AppState.addEventListener('change', check);
    return () => {
      clearInterval(timer);
      sub.remove();
    };
  }, []);
  return day;
}
