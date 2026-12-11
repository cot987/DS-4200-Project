# Professor feedback on submitted visualizations

Received around Dec 11, before the final website deadline (Dec 15). The final Word document must
include our response to the feedback on our presentation, so note what we changed and why. The professor numbers the charts by their order on
the website (`index.html`), so "Vis1" is the first chart on the page:

| Vis | Website title | Chart file |
| --- | --- | --- |
| 1 | What usually happens to a dog or cat at the shelter? | `charts/outcome_counts.png` |
| 2 | Who comes into the shelter? | `charts/age_by_sex.png` |
| 3 | Does age change what happens to an animal? | `charts/outcomes_by_life_stage.json` |
| 4 | Does coat color matter? | `charts/coat_color.json` |
| 5 | Are cats worse off than dogs? | `charts/dogs_vs_cats.png` |
| 6 | What decides how long an animal stays? | `charts/length_of_stay.json` |
| 7 | Does where a stray is found matter? (map) | `charts/map.json` |
| 8 | Which animals defied the odds? | `charts/defied_the_odds.json` |

There was no comment on Vis5 by itself or on Vis7 (the map).

## Feedback, word for word

**Vis1:** it is good to have the overview in the beginning but I am wondering since the title
mentions dogs and cats so I may want to see the data from dogs and cats separately. You can
consider facet or stacked bar plot. I may also consider to bring vis5 (Are cats worse off than
dogs?) here as a zoom in next to the vis1.

**Vis2:** It seems more like a trait plot (for gender) instead of overview. Again, you can keep
split as cat and dog to see if there any difference.

**Vis3:** Since on the right hand side you have already had the breakdown, on the left hand side,
consider to use raw count instead of percentage.

**Vis4:** vis itself is interesting. However, in the interpretation, we have not seen the data or
vis from health intake thus it is hard to compare. Consider to move this figure after the health
intake is explored.

**Vis6:** There are a lot of factors involved. The most important we want to explore is How the
health may related to how long they stay and also their final outcome. I want to have those 3
things only and consider a sankey plot. We have explore age and species in the other figures so we
can drop them here.

**Vis8:** the idea for the visualization is interesting. However, the difference between cat and
dog and hard to spot in the visualization. Since you mentioned age is important, maybe put age in
the vis design instead of species. You can also move this figure next to the earlier vis about the
age.

## What it means, as to-dos

- [x] **Vis1:** split the outcome counts by species, as small multiples (one panel each for dogs
      and cats) or as a stacked bar. Then put Vis5 right after it as a zoom-in.
- [x] **Vis2:** split the age histograms by species as well as sex. Relabel it "Traits", not
      "Overview", since it is about a trait (sex).
- [x] **Vis3:** on the left (the stacked bars by life stage), show counts, not percentages. The
      right-hand panel already shows the percentage breakdown for the stage you click.
- [x] **Vis4:** move the coat color chart after the chart that explores health at intake. Its
      text compares color with health (12% vs. 54% adoption), and the reader has not seen the
      health data yet at that point.
- [ ] **Vis6:** rebuild it as a Sankey diagram with only three steps: health at intake → length
      of stay → outcome. Drop age and species, since other charts already cover them.
- [ ] **Vis8:** encode age (life stage) in the design instead of species, since the cat/dog
      difference is hard to see. Move it next to Vis3.

Status (Dec 11, branch `prof-feedback-revisions`): Vis1–Vis4 done, Vis5 moved next to Vis1.
Vis6 (Sankey) and Vis8 (age redesign) not started. Vis8 stays last until it is redesigned, because it
colors bubbles by health, and moving it before the health chart would repeat the Vis4 problem.

## Common threads

1. **Show dogs and cats apart.** The title promises dogs *and* cats, so the overview charts should
   split by species (Vis1, Vis2).
2. **Order the story so each claim has been shown before it is used.** Health comes before coat
   color (Vis4), and related charts sit together: species next to the overview (Vis5 next to
   Vis1), age next to age (Vis8 next to Vis3).
3. **Fewer variables per chart.** Vis6 tried to show every factor. A focused chart (health → stay
   → outcome) makes the main point clearer.

## Possible new order (draft, not decided)

Following the moves above:

1. Vis1 outcomes, split by species (overview)
2. Vis5 cats vs. dogs (zoom-in on Vis1)
3. Vis2 age by sex, split by species (traits)
4. Vis3 outcomes by life stage, with counts
5. Vis8 defied the odds, encoded by age
6. Vis6 Sankey: health → length of stay → outcome
7. Vis4 coat color (now after health)
8. Vis7 map
