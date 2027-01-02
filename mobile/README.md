# Qiltsim app (iPhone and Android)

Expo SDK 58, React Native, TypeScript. It talks to the website's JSON API (`backend/api.py`,
`/api/v1`): same accounts, same workouts, same content. Nothing here holds a secret.

## Try it on a phone

1. Install Node LTS (nodejs.org, 22.13 or newer) on the computer and **Expo Go** on the phone.
2. In this folder: `npm install`, then `npx expo start`.
3. Scan the QR code (Expo Go on Android, the Camera app on iPhone). Phone and computer need
   the same Wi-Fi; if that doesn't work, `npx expo start --tunnel`.

New code came in and the app won't start? `npm install` again (there may be new packages),
then `npx expo start -c`.

It uses https://qiltsim.com. To point it at a server on your computer, start the site so the
phone can reach it and set the address first (PowerShell):
`$env:EXPO_PUBLIC_API_URL="http://192.168.1.20:5000"; npx expo start`

## Build the real app (Android)

Built on Expo's servers from `eas.json`; the free plan is enough. In this folder:

1. Once: `npx eas-cli@latest login`, then `npx eas-cli@latest init` (it writes the project's id
   into `app.json`: commit that, it's not a secret).
2. `npx eas-cli@latest build --platform android --profile preview`. The first time, let it make
   a new Android keystore: Expo keeps it, and every later version is signed with it.
3. Open the link it prints on the phone and install. No Google Play account needed.

`preview` is an APK to install from a link, `production` the bundle Google Play takes. Build
numbers go up by themselves.

## Build the real app (iPhone, through TestFlight)

Also on Expo's servers, no Mac needed; it takes a paid Apple developer account. In this folder,
in a terminal of your own (it asks for the Apple account's password, which belongs nowhere else):

`npx eas-cli@latest build --platform ios --profile testflight --auto-submit`

The first one was made on 2026-12-30. If it asks again: yes to a certificate, a profile and an
App Store Connect key (role App Manager), and plain "No" to push notifications (we only use the
phone's own reminders; "don't ask again" changes `eas.json`). It registers the app at Apple
with Sign in with Apple switched on (`usesAppleSignIn` in `app.json`), builds, and uploads to
TestFlight. `testflight` listens to the same channel as `preview`, so testers on both phones get
the same fixes; `production` is for the App Store itself.

## Send a fix to phones that have the app

Most changes need no new build. In this folder (after `npm install`):

`npx eas-cli@latest update --channel preview --environment preview --message "What changed"`

The app looks for it when it opens and starts with it the next time; on the Account page there's
"Restart to update" as soon as it's in. (`production` in both places: the Google Play one.)

It only reaches apps with the same `version` as `app.json`. So: **a new package with phone code
in it, a permission or an Expo upgrade means a new `version` and a new build**; a change to our
own screens means neither.

## Where things are

| Path                                                                                | What                                                                                                                                                                                                                                  |
| ----------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `src/app/`                                                                          | The screens. The file name is the address (Expo Router).                                                                                                                                                                              |
| `src/components/ui.tsx`                                                             | Text, buttons, cards, chips, sheets: every screen is made of these.                                                                                                                                                                   |
| `src/lib/theme.ts`, `fonts.ts`                                                      | Every colour, light and dark; the letters (headings Gabarito, text Figtree).                                                                                                                                                          |
| `src/components/Top.tsx`                                                            | The color at the top of every page, and what's behind the bar. The website's is "The colored top" in `app.css`.                                                                                                                       |
| `src/lib/api.ts`, `types.ts`                                                        | The one place that calls the server, and what it answers.                                                                                                                                                                             |
| `src/lib/auth.tsx`                                                                  | Guest, member, sign in, sign out. The token lives in the phone's keychain.                                                                                                                                                            |
| `src/app/apple.tsx`, `google.tsx`, `lib/signin.ts`                                  | Continue with Apple or Google, through the phone's browser and back (`backend/social_login.py`); an iPhone build asks Apple in the system's own window. On Android it needs a real build: Expo Go can't be opened by our own address. |
| `src/lib/workout.tsx`, `outbox.ts`                                                  | The workout in progress. Ticks, finishes and whole workouts are kept on the phone and sent in order, so a gym with no signal loses nothing.                                                                                           |
| `src/components/MacroLog.tsx`                                                       | Tap Protein, Carbs or Fat on the rings, type the grams: logged. The website's is `static/js/macro-add.js`.                                                                                                                            |
| `src/components/WeeklyCheck.tsx`                                                    | The weekly check on Macros: a new target when the scale says so. The rule and the words are the server's (`calorie_check.py`).                                                                                                        |
| `src/app/sources.tsx`, `components/SourcesLink.tsx`                                 | Where our numbers come from. The words are the website's (`src/art/sources.ts`, written by `scripts/make_sources.py`).                                                                                                                |
| `src/components/Menu.tsx`, `src/app/about.tsx`, `feedback.tsx`                      | The website's menu, About page and feedback form.                                                                                                                                                                                     |
| `src/lib/updates.ts`                                                                | Fixes that reach the phone without a new app (see above).                                                                                                                                                                             |
| `src/lib/diary.ts`, `food.tsx`                                                      | Food and weight: kept on the phone first and sent in order, like workouts.                                                                                                                                                            |
| `src/lib/saved.ts`, `things.ts`, `catalog.ts`                                       | My Workouts and favorites (`components/Favorites.tsx`, their rows and cards in `Thing.tsx`), and every exercise on the phone to search, filter (`components/Finder.tsx`) and add with no signal.                                      |
| `src/components/UpNext.tsx`, `lib/next.ts`                                          | Home's first card: what's next, Start and the week. The same rules as the website's `backend/next_up.py`, tested with the same cases, worked out here so they hold with no signal.                                                    |
| `src/components/Trained.tsx`, `lib/calendar.ts`                                     | My Workouts → Progress: the calendar, sets per muscle, personal bests. The sums are the server's (`backend/progress.py`).                                                                                                             |
| `src/app/add-food.tsx`, `lib/foods.ts`, `lib/everyday.ts`, `components/Scanner.tsx` | Looking a food up by name or barcode, and how much of it. Everyday foods (`src/art/foods.ts`, written by `scripts/make_foods.py`) show while typing, with no signal too.                                                              |
| `src/app/browse.tsx`, `components/ExerciseCard.tsx`                                 | Every list of exercises (a search, a muscle, the newest, A–Z), with the website's pictures. They come from the website and stay on the phone; the muscles show until then.                                                            |
| `src/app/search.tsx`, `lib/search.ts`                                               | One search over everything, from the top bar: while typing, with no signal. The same rules as the website's `backend/one_search.py`, tested with the same cases.                                                                      |
| `src/lib/programs.ts`, `together.ts`                                                | Train: the programs' headings and chips; supersets and circuits: what goes together and whose turn it is. The website's rules, tested here.                                                                                           |
| `src/components/Poster.tsx`, `BuildSheet.tsx`, `PublishSheet.tsx`, `src/app/coach/` | The big cards on Train, "Build", and the coach's workouts (`backend/coach.py`): everyone starts and saves them, an admin publishes one of their own from My workouts.                                                                 |
| `src/components/ShareButton.tsx`                                                    | Share, on an exercise, a program, a recipe, a workout and in the menu: always the website's address, which has its own picture (`backend/share_cards.py`).                                                                            |
| `src/lib/links.ts`, `src/app/+native-intent.ts`                                     | Which screen a link to the website opens, when it was tapped on an iPhone with the app (`backend/app_links.py` says which links come here). Needs a build from after 0.4.0.                                                           |
| `src/app/program/build.tsx`, `lib/own.ts`, `draft.ts`                               | Building your own program: the week, a day's sheet (`components/DaySheet.tsx`) and a mix for a day (`MixPicker.tsx`). The server plans it (`backend/own_programs.py`); it's on the phone only until it's saved.                       |
| `src/lib/recipes.ts`                                                                | Searching, sorting and filtering recipes, as the website does it.                                                                                                                                                                     |
| `src/components/Chart.tsx`                                                          | Every chart, drawn on the phone; the sums are in `src/lib/chart.ts`.                                                                                                                                                                  |
| `src/lib/alerts.ts`                                                                 | "Rest is over" on a locked phone, and the weekly weigh-in reminder. Both off until someone turns them on.                                                                                                                             |
| `src/art/`                                                                          | Body drawings, muscle groups and icons, written by `scripts/make_art.py` from the website's. Don't edit.                                                                                                                              |
| `assets/`                                                                           | Icon, splash and notification mark, written by `scripts/make_icons.py` (the website's icons too) from `mark.svg`.                                                                                                                     |
| `store/`                                                                            | The Google Play icon, feature graphic and description; `iphone/`: the App Store's.                                                                                                                                                    |

## Rules

- Look up the Expo docs for SDK 58 before using an API; it changes every release.
- Add packages with `npx expo install <name>` so the versions match the SDK.
- Before a commit: `npm run typecheck`, `npm test`, `npx prettier --check src`.
- A browser is not a phone. On a phone `100%` of something absolute leaves out its parent's
  padding (the bar's gold stopped short of its edge): give it a box without padding. The
  keyboard lies over the page: a screen with boxes to type in is a `Page` or `KeyboardRoom`.
  A thick border on one side bends around round corners: use a strip.
- The top bar (`components/TopBar.tsx`) lies over every page but Welcome and holds Back. It's
  see-through: the color behind it is the page's. A page is `<Page top={<Title>…</Title>}>`, with
  `color` when it's about one thing (a muscle, a day, a meal; gold without) and `over` when its
  first card lies half on the color. A page that scrolls by itself uses `Head` or `Strip` and
  `Colored` from `components/Top.tsx`. Its own buttons go beside the title, never in a header;
  a gold one on a gold top is `kind="ink"`.
- Swiping: the tabs are our own (`components/SwipeTabs.tsx`: the usual pager took slanted
  scrolls and sideways rows for itself), and every other page goes back on a right-swipe
  (`components/SwipeBack.tsx`). How far counts as a swipe is one number for both (`SIDEWAYS`).
  Anything on a page that swipes sideways itself goes in `<OwnSwipe>`; a row of chips or cards
  is a `<Row>` or `<Rail>`, which has it. Never return `true` from `onResponderGrant`: the page
  can't scroll from there.
- iOS and Android end a gesture differently: whatever a gesture switches on has to be switched
  off in `onTouchesCancelled` as well as `onFinalize` (iOS leaves the second out for a
  `Gesture.Manual()` when a list takes the touch).
- A number or two to type is a `<PopUp>` (near the top, clear of the keyboard); more is a
  `<Sheet>`.
- An iPhone shows one sheet at a time and has no key to close its number keys: use our own
  `<Modal>` (`components/Modal.tsx`; `<Sheet>` and `<PopUp>` do), never React Native's, and give
  a bare `<TextInput>` for numbers `inputAccessoryViewButtonLabel="Done"` (`<Field>` has it).
- Apple refuses an app that names other phones or stores: words like "Android" or "Google Play"
  only show on Android.
- A release build shrinks the code (R8), Expo Go doesn't: try the real build before a release.
- `outbox.ts` and `diary.ts` decide what's lost and what isn't: change them with a test.
- A new endpoint must be live on qiltsim.com before an app version that needs it.
- The app sends something new off the phone (or adds an SDK that does)? The privacy page and
  the Google Play Data safety answers change with it, before the release.
