"""Where our numbers come from: every calorie, macro, weight and training number people see,
in plain words, with a link to check it.

One list for the website (/sources) and the app (`mobile/src/art/sources.ts`, written by
`python mobile/scripts/make_sources.py`; a test says when that has to run again). The numbers
come from the code that uses them, so the page can't say something else than the app does.

Apple asks for this (App Review Guideline 1.4.1: say what a health number is based on), and
it's fair to anyone who follows one. A new number people act on gets a line here, in the same
commit. Only link what was read, and say so when a number is our own choice.
"""

from __future__ import annotations

from typing import List

import macros as mx

TITLE = "Where our numbers come from"
LEAD = (
    "The calories, macros, weights and plans here are built on published research and public "
    "health advice. Each one is below, with a link you can check. Where a number is our own "
    "choice, it says so."
)
CARE_TITLE = "An estimate, not medical advice"
CARE = (
    "These are averages for healthy adults, and yours can be different. Talk to a doctor or "
    "dietitian before you follow them if you're pregnant or breastfeeding, have diabetes, "
    "kidney disease or another health condition, take medicine every day, or have a history with food. "
    "They aren't for anyone under 18."
)


def _percent(share: float) -> str:
    return f"{abs(share) * 100:.0f}%"


def _kcal(n: float) -> str:
    return f"{n:,.0f}"


def _item(title: str, text: str, *links: tuple) -> dict:
    return {
        "title": title,
        "text": text,
        "links": [{"name": name, "url": url} for name, url in links],
    }


def sections() -> List[dict]:
    """[{title, items: [{title, text, links: [{name, url}]}]}]"""
    cut, keep, bulk = (mx.GOALS[g] for g in ("cut", "maintain", "bulk"))
    factors = [a["factor"] for a in mx.ACTIVITY.values()]
    low, high = min(factors), max(factors)
    shares = sorted(g["fat_share"] for g in mx.GOALS.values())
    women, men = mx.KCAL_FLOOR["female"], mx.KCAL_FLOOR["male"]
    nhlbi = (
        "National Heart, Lung, and Blood Institute",
        "https://www.nhlbi.nih.gov/health/educational/lose_wt/eat/calories",
    )
    return [
        {
            "title": "Calories",
            "items": [
                _item(
                    "What you burn at rest",
                    "The Mifflin-St Jeor formula: your weight, height, age and sex. It comes "
                    "from measuring 498 healthy adults.",
                    ("Mifflin and others, 1990", "https://pubmed.ncbi.nlm.nih.gov/2305711/"),
                ),
                _item(
                    "What you burn in a day",
                    f"That number times {low} to {high}, by how active you are. These are the "
                    "steps many calculators use, a rule of thumb, and the least certain part. "
                    "The UN food agency's own scale runs from 1.4 to 2.4, so ours can come out "
                    "low. Weigh in now and then and we offer a better number.",
                    (
                        "FAO: Human energy requirements",
                        "https://www.fao.org/3/y5686e/y5686e07.htm",
                    ),
                ),
                _item(
                    "To lose fat",
                    f"Cut is {_percent(cut['adjust'])} under what you burn, our own choice: "
                    f"{_kcal(2500 * -cut['adjust'])} kcal a day for someone who burns 2,500. US "
                    "health advice expects about 1 to 1½ pounds a week from 500 to 750 less.",
                    nhlbi,
                ),
                _item(
                    "The lowest we go",
                    f"{_kcal(women)} kcal a day for women and {_kcal(men)} for men, the low end "
                    "of what the same advice calls safe for most people. For less, work with a "
                    "doctor or dietitian.",
                    nhlbi,
                ),
                _item(
                    "To build muscle",
                    f"Bulk is {_percent(bulk['adjust'])} over what you burn, the careful end of "
                    "the 10 to 20% one review suggests for lifters.",
                    ("Iraki and others, 2019", "https://pubmed.ncbi.nlm.nih.gov/31247944/"),
                ),
            ],
        },
        {
            "title": "Protein, carbs and fat",
            "items": [
                _item(
                    "Protein",
                    f"For each kilogram you weigh: {keep['protein_per_kg']} g to maintain, "
                    f"{bulk['protein_per_kg']} g to build, {cut['protein_per_kg']} g to lose fat. "
                    "Research finds 1.4 to 2.0 g enough for most people who train, and 1.6 to "
                    "2.4 g useful while losing weight. Over a BMI of 30 we count from the weight "
                    "at 30, our own choice, so the target stays doable.",
                    (
                        "International Society of Sports Nutrition, 2017",
                        "https://pubmed.ncbi.nlm.nih.gov/28642676/",
                    ),
                    (
                        "Protein while losing weight, 2018",
                        "https://pubmed.ncbi.nlm.nih.gov/29182451/",
                    ),
                ),
                _item(
                    "Fat and carbs",
                    f"Fat is {_percent(shares[0])} to {_percent(shares[-1])} of your calories, "
                    "inside the 20 to 35% the US National Academies recommend. Carbs get what's "
                    "left, which can be under their 45 to 65% with this much protein.",
                    (
                        "National Academies, 2024",
                        "https://www.ncbi.nlm.nih.gov/books/NBK610333/",
                    ),
                ),
            ],
        },
        {
            "title": "Your weight",
            "items": [
                _item(
                    "Where your weight is going",
                    f"We count {_kcal(mx.KCAL_PER_KG)} kcal for a kilogram, or 3,500 for a pound. "
                    "Real weight loss slows down as you get lighter, so the line is worked out "
                    "again for every week.",
                    ("Hall, 2008", "https://pmc.ncbi.nlm.nih.gov/articles/PMC2376744"),
                ),
                _item(
                    "How much of it is fat",
                    f"About {_percent(mx.FAT_SHARE_OF_LOSS)} of lost weight, a common rule that "
                    "varies from person to person. For weight gained we count "
                    f"{_percent(mx.FAT_SHARE_OF_GAIN)}, our own guess.",
                    (
                        "Heymsfield and others, 2014",
                        "https://pubmed.ncbi.nlm.nih.gov/24447775/",
                    ),
                ),
                _item(
                    "Targets that adjust",
                    "We compare what you logged with what the scale did, and offer new calories "
                    "when they don't match. Researchers have tested the idea of reading what "
                    "people eat from repeated weigh-ins. The exact rule is ours.",
                    (
                        "Sanghvi and others, 2015",
                        "https://pmc.ncbi.nlm.nih.gov/articles/PMC4515869",
                    ),
                ),
                _item(
                    "Body fat from a tape measure",
                    "The US Navy's formulas. In its own test the one for men was typically off "
                    "by about 3.5 points of body fat, so watch the change, not the number.",
                    (
                        "Navy formula for men, 1984",
                        "https://apps.dtic.mil/sti/pdfs/ADA143890.pdf",
                    ),
                    (
                        "Navy formula for women, 1984",
                        "https://apps.dtic.mil/sti/pdfs/ADA146456.pdf",
                    ),
                ),
                _item(
                    "The healthy minimum",
                    "Lines stop at a BMI of 18.5. Below that, the CDC counts an adult as "
                    "underweight. BMI is a rough check, not a diagnosis.",
                    (
                        "CDC: Adult BMI categories",
                        "https://www.cdc.gov/bmi/adult-calculator/bmi-categories.html",
                    ),
                ),
            ],
        },
        {
            "title": "Training",
            "items": [
                _item(
                    "When to lift more",
                    "Every rep on every set means one step up next time. The American College of "
                    "Sports Medicine suggests 2 to 10% more once you can do a rep or two over "
                    "the plan. When to go down is our own rule.",
                    ("ACSM, 2009", "https://pubmed.ncbi.nlm.nih.gov/19204579/"),
                ),
                _item(
                    "Estimated one-rep max",
                    "Epley's formula: the weight × (1 + reps ÷ 30). Formulas like it do best "
                    "under 10 reps. It shows progress. It isn't a weight to go and try.",
                    (
                        "Mayhew and others, 2008",
                        "https://pubmed.ncbi.nlm.nih.gov/18714230/",
                    ),
                ),
                _item(
                    "How our programs are built",
                    "Most of them train the big muscles at least twice a week, with enough hard "
                    "sets and time to rest, as the American College of Sports Medicine's 2026 "
                    "guidelines and a review of rest times suggest.",
                    (
                        "ACSM guidelines, 2026",
                        "https://acsm.org/resistance-training-guidelines-update-2026/",
                    ),
                    (
                        "Singer and others, 2024",
                        "https://pubmed.ncbi.nlm.nih.gov/39205815/",
                    ),
                ),
                _item(
                    "How much to move",
                    "For health, US guidelines ask adults for 150 minutes of moderate activity "
                    "and two days of strength work a week.",
                    (
                        "CDC: Adult activity",
                        "https://www.cdc.gov/physical-activity-basics/guidelines/adults.html",
                    ),
                ),
            ],
        },
        {
            "title": "Food",
            "items": [
                _item(
                    "Calories and macros in food",
                    "Everyday foods and our recipes use the US Department of Agriculture's "
                    "numbers. Barcodes go to Open Food Facts first, which volunteers fill in. If "
                    "the label says something else, go by the label.",
                    ("USDA FoodData Central", "https://fdc.nal.usda.gov/"),
                    ("Open Food Facts", "https://world.openfoodfacts.org/"),
                ),
            ],
        },
    ]
