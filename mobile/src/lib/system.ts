import { Platform } from 'react-native';

const android = Platform.OS === 'android' ? Platform.constants.Release : '';
/** "iOS 27.0", "Android 16": what goes with feedback and with a crash. */
export const SYSTEM = android ? `Android ${android}` : `iOS ${String(Platform.Version)}`;
