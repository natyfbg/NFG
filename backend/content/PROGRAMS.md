# Writing a program

One file in `programs/` is one program: `<slug>.yaml`. The content sync turns it into the
weeks and days people train. `program_content.py` checks every file and names every problem;
the tests load them all.

## The top of the file

| Key | What it is |
| --- | --- |
| `slug`, `title`, `accent`, `order` | The slug is the file name. `order` is its place on the page: 10s lose fat, 20s build muscle, 30s both. |
| `status` | `draft` shows it only to admins, `published` to everyone. New ones start as a draft; Nate publishes. |
| `for` | `lose_fat`, `build_muscle` or `recomp`: the heading it's under on Programs. |
| `where` | `gym` or `home` when it's made for one place. Leave it out for both, and give every gym-only exercise a `home:` swap. |
| `kit` | What it takes at home: "No equipment", "Dumbbells, bench, band". |
| `goal`, `summary` | The small line over the title and the text on the card (the card shows two lines of it). |
| `weeks`, `session_minutes` | How long, and roughly how long a session is. A test compares the minutes with what the days add up to. |
| `rules` | The plain lines under "How this plan works". |

## Phases: how much, week by week

Phases cover every week exactly once. Name a light one Deload, Easy week, Reset, Check or Keep
it: the workout then suggests lighter weights by itself (`progression.EASY_PHASES`). Each gives `sets`, `reps` and `rest` for `main` (the
compound lifts) and `accessory` (the rest). It can also name `heavy`, `volume`, `power`,
`hold`, `cardio` and `long`; an exercise takes one with `role:`. Without `role:` a compound
lift is `main` and anything else `accessory`. A level can have its own `phases`.

Times are written "30 s" or "20 min", and the logger then asks for time instead of reps.
"each side" is added by itself to a move that trains one side at a time.

## Days

    - label: Upper A
      focus: Chest + back
      items:
        - {exercise: dumbbell-bench-press, with: A}
        - {exercise: seated-cable-row, with: A}
        - {exercise: cable-lateral-raise, reps: "12–15", note: "Quote a note with a : or ? in it."}

- `with: A` puts exercises in a superset (two) or a circuit (three or more). They have to be
  in a row. All of them get the first one's sets, the phase's `quick` time between them
  (15 s when it isn't given), and the last one's rest after the round. The logger goes from
  one to the next by itself.
- `sets`, `reps`, `rest` on an exercise win over the phase.
- `custom: Name` is something without an exercise page.
- Day labels are part of people's saved progress. Changing one orphans the days they ticked.

## What a good one looks like

Tests hold every program that says where it's for (`where:`) to the first four:

1. Only published exercises, and none above the level it's in.
2. Chest, back, quads, hamstrings and glutes on at least two days a week.
3. Between about 6 and 20 hard sets a week for chest, back, quads and hamstrings in its hardest
   weeks. A muscle that helps counts half a set, a jump doesn't count. Glutes go higher: nearly
   every leg exercise trains them.
4. The minutes on the card are close to what the days add up to.
5. Something gets harder every few weeks. A heavy program has an easier week every 4–8 weeks,
   a longer light one at the end.
6. One line about food that names the matching goal in Macros: Cut, Bulk or Maintain.
7. Beginners get the line about seeing a doctor first.

## The research behind the numbers

Read in December 2026, mostly as abstracts and summaries, not the full papers. These are
averages: they say where to start, not what's right for one person.

**Lifting**

- Twice a week per muscle, about 10 weekly sets for size, 2–3 heavy sets for strength. Bands,
  body weight and training at home work, and going to failure isn't needed. American College of
  Sports Medicine, 2026, from 137 reviews:
  https://acsm.org/resistance-training-guidelines-update-2026/
- More weekly sets give more growth, a little less for each one added. Pelland et al.:
  https://sportrxiv.org/index.php/server/preprint/view/460
- Closer to failure helps size, less clearly strength. Robinson et al., 2024:
  https://www.fau.edu/newsdesk/articles/muscle-growth-strength-study
- Stopping 1–2 reps short grew about as much muscle as failure:
  https://pubmed.ncbi.nlm.nih.gov/38393985/
- Resting over a minute is slightly better for size; past 90 s nothing more was seen. Singer et
  al., 2024: https://pubmed.ncbi.nlm.nih.gov/39205815/
- Full body or split makes no difference when the weekly sets are the same. Ramos-Campo et al.,
  2024: https://pubmed.ncbi.nlm.nih.gov/38595233/
- Push-ups with a light load grew chest and arms about like bench press:
  https://pmc.ncbi.nlm.nih.gov/articles/PMC5812864
- Hip thrusts and squats grow the glutes equally, squats add thigh. Plotkin et al., 2023:
  https://pmc.ncbi.nlm.nih.gov/articles/PMC10349977/
- Easier weeks: what coaches do, usually every 4–8 weeks:
  https://shura.shu.ac.uk/35313/3/Bell-APracticalApproach(AM).pdf

**Losing fat**

- 150 minutes or more of cardio a week for a clearly smaller waist and less body fat, over 116
  trials. Jayedi et al., 2024: https://pmc.ncbi.nlm.nih.gov/articles/PMC11672165/
- Intervals and steady cardio lose about the same fat; intervals take less time:
  https://pubmed.ncbi.nlm.nih.gov/28401638/
- Circuits lose fat and add a little muscle. Best results: 2–3 a week, 21–30 sessions in all, 3
  rounds, 12 or more reps, 10–30 s between moves:
  https://pmc.ncbi.nlm.nih.gov/articles/PMC8145598/
- Supersets give about the same strength and size in less time. Zhang et al., 2025:
  https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12011898/
- Eating about 500 kcal a day under maintenance stops muscle gain but not strength gain. Murphy
  and Koehler, 2022: https://www.pubmed.gov/34623696/
- Protein while losing weight: 1.6–2.4 g per kg a day: https://pubmed.ncbi.nlm.nih.gov/29182451/
- Around 7,000 steps a day already does most of what steps do for health. Lancet Public Health,
  2025: https://www.eurekalert.org/news-releases/1092050

**Both at once**

- People who already train can lose fat and gain muscle together, with enough protein and hard
  sets. Barakat et al., 2020: https://www.livescience.com/how-to-lose-fat-and-gain-muscle and a
  10-week trial from 2026: https://link.springer.com/article/10.1007/s00421-026-06209-6
- Cardio next to lifting doesn't cost size or strength. It may cost some jump and sprint power
  when both are in one session, which is why Strong and Fit keeps them apart. Schumann et al.,
  2022: https://link.springer.com/article/10.1007/s40279-021-01587-7
