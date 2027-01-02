/* The app's letters, the same pair as the website's (backend/static/css/app.css). To try
   another one: its package, this file, and there. Ordinary files in the app's code, so a new
   font reaches phones with an update, no new build. */
import { Figtree_500Medium } from '@expo-google-fonts/figtree/500Medium';
import { Figtree_600SemiBold } from '@expo-google-fonts/figtree/600SemiBold';
import { Figtree_700Bold } from '@expo-google-fonts/figtree/700Bold';
import { Gabarito_800ExtraBold } from '@expo-google-fonts/gabarito/800ExtraBold';

/** What to load before the first page. */
export const FONTS = {
  Figtree_500Medium,
  Figtree_600SemiBold,
  Figtree_700Bold,
  Gabarito_800ExtraBold,
};

/** By what they're for: reading, labels, what matters, and headings. */
export const font: Record<'medium' | 'semi' | 'bold' | 'head', keyof typeof FONTS> = {
  medium: 'Figtree_500Medium',
  semi: 'Figtree_600SemiBold',
  bold: 'Figtree_700Bold',
  head: 'Gabarito_800ExtraBold',
};
