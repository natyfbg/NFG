"""What people log every day, so a plain "egg" finds a boiled egg before Egg Benedict.

USDA FoodData Central's own numbers (public domain), read in December 2026. A line is
    its number there | the name we show | other words people type | kcal protein carbs fat
    in 100 g | what people measure it in, the likeliest first, in grams
The likelier food goes first: that's the order people see. Cooked foods are the ones without
added oil where USDA has that, and "4 oz" stands in where USDA gives no household measure.
After a change: `python mobile/scripts/make_foods.py` (the app has the list on the phone).
"""

LIST = """
2707154 | Egg, boiled | whole hard soft poached cooked | 143 12.4 0.96 9.96 | 1 egg 50; 1 cup 135
2707155 | Egg, fried | whole cooked | 185 11.58 0.91 15 | 1 egg 55
2707205 | Egg, scrambled, no added fat | whole cooked omelet omelette | 143 12.36 0.96 9.93 | 1 egg 50; 1 cup 135
2707152 | Egg, raw | whole | 143 12.4 0.96 9.96 | 1 egg 50; 1 cup 245
2707170 | Egg white, cooked | boiled scrambled no added fat | 52 10.67 2.35 0 | 1 egg white 33; 1 cup 135
2705968 | Chicken breast, grilled, no skin | cooked skinless boneless | 176 29.62 0 5.45 | 1 medium breast 120; 1 small breast 105; 1 large breast 135; 1 cup, diced 135
2705956 | Chicken breast, baked, no skin | cooked roasted broiled skinless boneless | 161 30.22 0 3.52 | 1 medium breast 120; 1 small breast 105; 1 large breast 135; 1 cup, diced 135
2706040 | Chicken thigh, grilled, no skin | cooked skinless boneless | 192 24.07 0 9.91 | 1 medium thigh 70; 1 small thigh 65; 1 large thigh 90; 1 cup, diced 135
2706003 | Chicken drumstick, baked, no skin | cooked roasted broiled skinless leg | 154 24.1 0 5.67 | 1 medium drumstick 50; 1 small drumstick 40; 1 large drumstick 65
2706057 | Chicken wing, baked | cooked roasted broiled | 252 23.6 0 16.74 | 1 wing 35; 1 drummette 22
2706091 | Ground chicken, cooked | mince minced | 201 27.14 0 10.31 | 1 patty 60; 1 cup 130
2646170 | Chicken breast, raw, no skin | skinless boneless | 112 22.5 0 1.93 | 4 oz 113; 8 oz 227
2646171 | Chicken thigh, raw, no skin | skinless boneless | 149 18.6 0 7.92 | 4 oz 113; 8 oz 227
2706092 | Chicken nuggets | tenders fried | 307 15.92 14.93 20.36 | 1 nugget 16; 1 cup 140
2706109 | Turkey breast, roasted, no skin | cooked light white meat skinless | 139 28.81 0 2.06 | 1 thick slice 85; 1 medium slice 60; 1 thin slice 30; 1 cup, diced 135
171506 | Ground turkey, cooked | mince minced | 203 27.4 0 10.4 | 4 oz 113; 6 oz 170
172941 | Turkey breast, deli slices | sliced lunch meat | 106 14.8 2.2 3.77 | 2 oz 57
171797 | Ground beef, cooked, 80% lean | 20 fat mince minced patty | 270 25.8 0 17.8 | 4 oz 113; 6 oz 170
174032 | Ground beef, cooked, 85% lean | 15 fat mince minced patty | 250 25.9 0 15.4 | 4 oz 113; 6 oz 170
174031 | Ground beef, cooked, 90% lean | 10 fat mince minced patty | 217 26.1 0 11.8 | 4 oz 113; 6 oz 170
174752 | Ground beef, cooked, 93% lean | 7 fat mince minced patty | 193 26.2 0 8.94 | 4 oz 113; 6 oz 170
174036 | Ground beef, raw, 80% lean | 20 fat mince minced | 254 17.2 0 20 | 4 oz 113; 8 oz 227
174030 | Ground beef, raw, 90% lean | 10 fat mince minced | 176 20 0 10 | 4 oz 113; 8 oz 227
2705824 | Steak, cooked | beef grilled | 229 27 0 12.88 | 1 regular steak 160; 1 thin steak 120; 1 thick steak 240
2705832 | Sirloin steak, cooked | beef grilled | 239 27.14 0 13.98 | 1 regular steak 160; 1 thin steak 120; 1 thick steak 240
2705828 | Ribeye steak, cooked | beef grilled rib eye | 260 24.99 0 17.73 | 1 regular steak 240; 1 thin steak 180; 1 thick steak 360
168253 | Pork chop, cooked, lean | broiled grilled loin | 173 27.6 0 6.08 | 4 oz 113; 6 oz 170
168250 | Pork tenderloin, roasted | cooked baked lean | 143 26.2 0 3.51 | 4 oz 113; 6 oz 170
2705889 | Bacon, cooked | pork fried | 468 33.92 1.7 35.09 | 1 medium slice 8; 1 thin slice 5; 1 thick slice 12
2706191 | Pork sausage, cooked | breakfast links patty | 325 18.53 1.42 27.25 | 1 breakfast link 20; 1 patty 35; 1 bun-size link 75
173864 | Ham, sliced | deli lunch meat pork cooked | 164 16.6 3.63 8.8 | 1 slice 28; 2 oz 57
2706166 | Hot dog, no bun | frankfurter sausage | 310 11.7 2.89 28 | 1 hot dog 57; 1 footlong 88
2705907 | Ground lamb, cooked | mince minced | 281 24.55 0 19.49 | 1 patty 85; 1 cup 125
2705860 | Beef jerky | dried | 410 33.2 11 25.6 | 1 oz 28; 1 cup, pieces 90
175168 | Salmon, baked, no added fat | fish cooked grilled broiled atlantic farmed fillet | 206 22.1 0 12.4 | 1 regular fillet 140; 1 large fillet 210; 4 oz 113
2706284 | Salmon, raw | fish fillet | 188 20.44 0 11.16 | 4 oz 113; 6 oz 170
334194 | Tuna, canned in water, light | fish can drained | 90 19 0.08 0.94 | 3 oz 85; 4 oz 113
175158 | Tuna, canned in water, white | fish can drained albacore | 128 23.6 0 2.97 | 3 oz 85; 4 oz 113
171956 | Cod, baked, no added fat | fish cooked grilled broiled white fillet | 105 22.8 0 0.86 | 1 regular fillet 140; 4 oz 113
175177 | Tilapia, baked, no added fat | fish cooked grilled broiled white fillet | 128 26.2 0 2.65 | 1 regular fillet 90; 1 large fillet 135; 4 oz 113
2706363 | Shrimp, steamed or boiled | prawns cooked seafood | 90 17.19 1.15 1.28 | 1 large shrimp 15; 1 medium shrimp 10; 1 cup 135
2706293 | Sardines, canned | fish can | 208 24.62 0 11.45 | 1 can 75; 1 sardine 12
172475 | Tofu, firm | raw soy | 144 17.3 2.78 8.72 | 3 oz 85; 4 oz 113
172467 | Tempeh, cooked | soy | 195 19.9 7.62 11.4 | 3 oz 85; 4 oz 113
2707436 | Edamame, cooked | soy beans | 140 11.54 8.63 7.58 | 1 cup 160
173180 | Whey protein powder | shake scoop | 352 78.1 6.25 1.56 | 1 typical scoop 30
2710726 | Protein shake, ready to drink | bottle | 61 6.59 0.85 3.38 | 1 cup 256; 1 bottle (14 fl oz) 448
2705386 | Milk, 2% | reduced fat cow dairy | 50 3.36 4.9 1.9 | 1 cup 244
2705385 | Milk, whole | full fat cow dairy | 61 3.27 4.63 3.2 | 1 cup 244
2705387 | Milk, 1% | low fat lowfat cow dairy | 43 3.38 5.18 0.95 | 1 cup 244
2705388 | Milk, skim | fat free nonfat cow dairy | 34 3.43 4.92 0.08 | 1 cup 244
2705405 | Soy milk, unsweetened | soya | 38 3.55 1.29 2.12 | 1 cup 244
2705409 | Almond milk, unsweetened | | 15 0.55 0.34 1.22 | 1 cup 244
2705412 | Oat milk | | 45 0.66 5.37 2.33 | 1 cup 244
2705424 | Greek yogurt, plain, nonfat | fat free yoghurt | 59 10.3 3.64 0.37 | 1 small container 150; 1 cup 245
2705422 | Greek yogurt, plain, whole milk | full fat yoghurt | 94 8.78 4.75 4.39 | 1 small container 150; 1 cup 245
2705417 | Yogurt, plain | yoghurt natural | 63 5.25 7.04 1.55 | 1 container (6 oz) 170; 1 cup 245
2705756 | Cottage cheese, low fat | lowfat | 82 11 4.31 2.3 | 1/2 cup 113; 1 cup 226
2705709 | Cheddar cheese | | 409 23.3 2.44 34 | 1 slice 21; 1 oz 28; 1 cup, shredded 113
2705722 | Mozzarella cheese | string stick | 296 23.7 4.44 20.4 | 1 slice 21; 1 stick 28; 1 cup, shredded 113
2705764 | American cheese | | 340 16.79 7.16 27.16 | 1 slice 21
2705730 | Parmesan cheese | | 412 29.87 8.36 28.75 | 1 tablespoon 5; 1 oz 28
2705714 | Feta cheese | | 273 19.71 5.58 19.08 | 1 oz 28; 1 cup, crumbled 150
173418 | Cream cheese | | 350 6.15 5.52 34.4 | 1 oz 28
2710155 | Butter | | 743 0.85 0.06 82.2 | 1 tablespoon 14; 1 pat 7
2705597 | Heavy cream | whipping | 343 2.02 3.8 35.56 | 1 cup 240
2705614 | Sour cream | | 196 3.07 5.56 17.99 | 1 tablespoon 15; 1 cup 240
2705630 | Ice cream, vanilla | | 207 3.5 23.6 11 | 1 scoop 120; 1 cup 135
2708408 | White rice, cooked | steamed boiled jasmine basmati no added fat | 129 2.67 27.99 0.28 | 1 cup 158
2708414 | Brown rice, cooked | steamed boiled no added fat | 123 2.43 25.76 1.11 | 1 cup 195
2708489 | Oats, dry | raw rolled uncooked porridge | 379 13.15 67.7 6.52 | 1/2 cup 40; 1 cup 80
2708380 | Oatmeal, cooked | oats porridge | 76 2.18 11.17 2.63 | 1 cup 240
2708357 | Pasta, cooked | spaghetti macaroni penne noodles boiled | 157 5.76 30.68 0.92 | 1 cup 140
2708400 | Quinoa, cooked | no added fat | 120 4.38 21.21 1.91 | 1 cup 170
2708441 | Couscous, cooked | plain | 111 3.77 23.11 0.16 | 1 cup 160
2707598 | White bread | toast slice | 267 9.43 49.2 3.59 | 1 slice 28; 1 thick slice 43
2707709 | Whole wheat bread | toast slice brown wholemeal | 254 12.3 43.1 3.55 | 1 slice 36; 1 thick slice 43
2707684 | Bagel | plain | 264 10.56 52.38 1.32 | 1 regular 105; 1 small 69; 1 large 131
2707824 | Flour tortilla | wrap wheat | 306 8.2 49.38 7.99 | 1 medium 45; 1 small 33; 1 large 71
2707823 | Corn tortilla | | 218 5.7 44.64 2.85 | 1 medium 28; 1 small 18; 1 large 44
2707613 | Naan | bread | 311 11.09 50.23 7.28 | 1 whole naan 177; 1/4 naan 44
2707616 | Pita bread | | 275 9.1 55.7 1.2 | 1 medium pita 57; 1 small pita 28; 1 large pita 85
2708461 | Granola | cereal | 420 9.82 67.35 13.01 | 1/2 cup 55; 1 cup 110
2708453 | Corn flakes | cereal | 365 6.4 79.52 1.6 | 1 cup 30
2708304 | Pancakes, plain | | 282 7.41 35.32 12.07 | 1 medium pancake 50; 1 small pancake 20; 1 large pancake 90
2708312 | Waffle | plain | 309 7.42 48.39 9.49 | 1 medium waffle 75; 1 small waffle 40
2709152 | Ramen noodle soup | instant noodles | 66 1.53 9.04 2.64 | 1 cup 245; 1 container 440
2708167 | Saltine crackers | | 418 9.46 74.05 8.64 | 5 crackers 15; 1 cracker 3
2708216 | Popcorn | | 518 9.13 54.99 30.57 | 1 small bag 28; 1 microwave bag 85
2709383 | Potato, baked | jacket cooked | 93 1.95 21.45 0.1 | 1 medium 285; 1 small 230; 1 cup 130
2709395 | Potato, boiled | cooked no added fat | 93 2.49 21.07 0.13 | 1 medium 170; 1 small 130; 1 large 300
2709699 | Sweet potato, baked | cooked yam no added fat | 82 1.64 17.98 0.39 | 1 medium 150; 1 small 80; 1 large 235
2709492 | Mashed potato | | 114 2.15 17.6 4.07 | 1 cup 250
2709456 | French fries | potato chips | 225 2.5 23.23 14.07 | 10 fries 50; 1 fry 5
2709421 | Potato chips | crisps | 532 6.39 53.83 33.98 | 1 small bag 28; 1 medium bag 57; 1 chip 2
2709645 | Broccoli, cooked | steamed boiled no added fat | 41 2.67 6.51 0.35 | 1 cup 155; 1 floret 10
2709643 | Broccoli, raw | | 39 2.57 6.27 0.34 | 1 cup 90; 1 floret 10
2709614 | Spinach, raw | baby | 27 2.85 2.41 0.62 | 1 cup 25
2709615 | Spinach, cooked | steamed no added fat | 33 3.41 3.1 0.7 | 1 cup 180
2709660 | Carrots, raw | baby | 44 0.87 9.68 0.24 | 1 carrot 60; 1 baby carrot 10; 1 cup 120
2709664 | Carrots, cooked | steamed boiled no added fat | 50 0.98 10.67 0.36 | 1 cup 155
2709852 | Green beans, cooked | steamed boiled no added fat | 42 2.05 7.7 0.29 | 1 cup 140
2709834 | Asparagus, cooked | steamed no added fat | 21 2.36 4.16 0.13 | 1 spear 16; 1 cup 180
2709897 | Cauliflower, cooked | steamed boiled no added fat | 26 1.99 5.16 0.29 | 1 cup 155
2709881 | Brussels sprouts, cooked | steamed boiled no added fat | 45 3.51 9.3 0.31 | 1 cup 155; 1 sprout 20
169292 | Zucchini, cooked | courgette squash boiled | 15 1.14 2.69 0.36 | 1 cup 180
2709889 | Cabbage, cooked | green boiled no added fat | 32 1 6.63 0.24 | 1 cup 150
2709959 | Green peas, cooked | boiled no added fat | 84 5.63 15.01 0.42 | 1 cup 160
2709910 | Corn, cooked | sweetcorn cob ear no added fat | 86 3.26 18.64 1.35 | 1 cup 165; 1 ear 105
2709719 | Tomato, raw | | 20 0.82 4.04 0.31 | 1 plum tomato 60; 1 cherry tomato 17; 1 slice 20
2709784 | Cucumber, raw | | 16 0.62 2.95 0.18 | 1 cup 120; 1 cucumber 200
2709799 | Bell pepper, raw | red green yellow capsicum | 27 0.81 5.72 0.12 | 1 pepper 120; 1 cup 150
2709795 | Onion, raw | | 38 0.86 8.46 0.08 | 1 onion 148; 1 slice 15; 1 cup 160
2709789 | Lettuce, raw | salad | 20 0.92 3.69 0.1 | 1 cup 35; 1 leaf 8
2709793 | Mushrooms, raw | | 31 2.9 4.13 0.35 | 1 cup 70; 1 mushroom 18
2709599 | Kale, raw | | 43 2.92 4.42 1.49 | 1 cup 25
2709778 | Celery, raw | | 17 0.49 3.32 0.16 | 1 stalk 40; 1 cup 120
2707363 | Black beans, canned | cooked no added fat | 134 8.87 24.34 0.43 | 1/2 cup 90; 1 cup 180
2707383 | Kidney beans, canned | cooked no added fat red | 135 8.7 24.72 0.6 | 1/2 cup 90; 1 cup 180
2707375 | Pinto beans, canned | cooked no added fat | 137 7.66 25.27 0.93 | 1/2 cup 90; 1 cup 180
2707396 | Refried beans | | 90 4.98 13.55 2.01 | 1/2 cup 130; 1 cup 260
2707418 | Chickpeas, canned | garbanzo beans cooked no added fat | 146 8.19 22.45 3.24 | 1/2 cup 90; 1 cup 180
2707425 | Lentils, cooked | boiled dal no added fat | 115 8.97 20.01 0.38 | 1/2 cup 90; 1 cup 180
2707402 | Hummus | houmous plain | 243 7.35 14.9 17.1 | 2 tablespoons 30; 1 tablespoon 15
2709224 | Banana | raw | 97 0.74 22.71 0.28 | 1 banana 126; 1 cup 150
2709215 | Apple | raw | 61 0.17 14.8 0.15 | 1 medium apple 200; 1 small apple 165; 1 large apple 242
2709171 | Orange | raw | 50 0.92 11.78 0.14 | 1 orange 154; 1 cup 180
2709164 | Clementine | raw mandarin tangerine | 53 0.81 13.34 0.31 | 1 clementine 85
2709283 | Strawberries | raw berries | 36 0.64 7.96 0.22 | 1 cup 150; 1 strawberry 18
2709275 | Blueberries | raw berries | 64 0.7 14.57 0.31 | 1 cup 150
2709281 | Raspberries | raw berries | 57 1.01 12.9 0.19 | 1 cup 150
2709237 | Grapes | raw | 83 0.9 19.4 0.2 | 1 cup 150; 1 grape 7
2709242 | Mango | raw | 60 0.82 14.98 0.38 | 1 cup 165; 1 mango 210
2709260 | Pineapple | raw | 60 0.46 14.09 0.21 | 1 cup 165; 1 slice 56
2709270 | Watermelon | raw | 30 0.61 7.55 0.15 | 1 cup 155; 1 medium wedge 325
2709249 | Peach | raw nectarine | 46 0.91 10.1 0.27 | 1 peach 150; 1 cup 155
2709254 | Pear | raw | 59 0.37 15.18 0.15 | 1 pear 180; 1 cup 125
2709239 | Kiwi | raw kiwifruit | 64 1.06 14 0.44 | 1 kiwi 75; 1 cup 180
2709223 | Avocado | raw | 160 2 8.53 14.66 | 1/2 avocado 75; 1 avocado 150; 1 slice 15
2709203 | Dates | dried medjool | 282 2.45 75.03 0.39 | 1 date 8; 1 cup 160
2709212 | Raisins | dried | 299 3.3 79.32 0.25 | 1 small box 43; 1 miniature box 14
2707537 | Peanut butter | | 598 22.21 22.31 51.36 | 2 tablespoons 32; 1 tablespoon 16
2707533 | Almond butter | | 641 20.67 21.11 52.72 | 2 tablespoons 32; 1 tablespoon 16
2707485 | Almonds | nuts | 598 20.96 21.01 52.54 | 1 oz 28; 10 almonds 12; 1 cup 141
2707512 | Peanuts | nuts | 587 24.35 21.26 49.66 | 1 oz 28; 1 cup 146
2707493 | Cashews | nuts | 574 15.31 32.69 46.35 | 1 oz 28; 10 cashews 15; 1 cup 130
2707531 | Walnuts | nuts | 730 14.56 10.91 69.74 | 1 oz 28; 1 cup 120
2707504 | Mixed nuts | | 610 19.59 20.9 53.82 | 1 oz 28; 1 cup 142
2707590 | Chia seeds | | 486 16.54 42.12 30.74 | 1 oz 28; 1 cup 168
2707588 | Flax seeds | flaxseed linseed | 545 18.04 34.36 37.28 | 1 oz 28; 1 cup 168
2710186 | Olive oil | cooking extra virgin | 900 0 0 100 | 1 tablespoon 14
2710204 | Mayonnaise | mayo | 680 0.96 0.57 74.85 | 1 tablespoon 13.8
2710212 | Ranch dressing | salad | 430 1.32 5.9 44.54 | 2 tablespoons 30; 1 tablespoon 15
2709733 | Ketchup | catsup | 109 1.08 27.1 0.32 | 1 tablespoon 17; 1 packet 10
169640 | Honey | | 304 0.3 82.4 0 | 1 tablespoon 21
2710258 | Sugar, white | granulated table | 401 0 99.6 0.32 | 1 teaspoon 4.2; 1 cup 200
2710301 | Jam | jelly preserves | 278 0.37 68.86 0.07 | 1 tablespoon 20
2710328 | Chocolate | milk candy bar | 535 7.65 59.4 29.66 | 1 bar 45; 1 piece 8
2710336 | Dark chocolate | candy bar | 550 5.09 59.97 32.2 | 1 bar 45; 1 piece 8
2707909 | Chocolate chip cookie | biscuit | 492 5.1 65.36 24.72 | 1 medium cookie 30; 1 small cookie 20; 1 large cookie 45
2708062 | Doughnut | donut | 426 5.52 49.52 22.86 | 1 doughnut 75
2708615 | Cheese pizza, thin crust | plain restaurant takeout | 266 11.39 33.33 9.69 | 1 large slice 86; 1 medium slice 63
2706920 | Hamburger | beef burger bun | 288 17.51 20.68 14.38 | 1 hamburger 145
2706888 | Cheeseburger | beef burger bun | 296 17.87 18.71 16.15 | 1 cheeseburger 165
2708543 | Chicken burrito, with cheese | | 244 13.74 28.33 8.06 | 1 regular burrito 220; 1 large burrito 330
2708515 | Beef taco, corn tortilla | cheese | 249 15.47 15.3 13.94 | 1 taco 105
2708811 | Mac and cheese | macaroni | 223 8.68 23.08 10.5 | 1 cup 230
2706983 | Turkey sandwich, on wheat | bread | 187 13.05 24.56 3.88 | 1 sandwich 115; 1 large sandwich 175
2710375 | Coffee, black | brewed | 1 0.12 0 0.02 | 1 cup 240; 1 small 360; 1 medium 480
2709186 | Orange juice | oj | 47 0.77 10.17 0.34 | 1 cup 248; 1 juice box 209
174852 | Cola | soda soft drink coke pop | 42 0 10.4 0.25 | 1 can (12 fl oz) 372
2710771 | Sports drink | electrolyte | 26 0 6.43 0 | 1 bottle (20 fl oz) 620; 1 cup 248
2710616 | Beer | alcohol lager | 43 0.46 3.55 0 | 1 can or bottle (12 fl oz) 360
2710688 | Red wine | alcohol | 85 0.07 2.61 0 | 1 glass 180
"""  # noqa: E501


def _read(line: str):
    fdc, name, also, per, measures = (part.strip() for part in line.split("|"))
    portions = tuple(
        (label, float(grams)) for label, grams in (m.rsplit(None, 1) for m in measures.split(";"))
    )
    return int(fdc), name, also, tuple(float(n) for n in per.split()), portions


BASICS = tuple(_read(line) for line in LIST.strip().splitlines())
