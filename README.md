# The World on Saturday — 5 December 2026

[![make.fun bounty](https://make.fun/badge/news-image-20261205.svg)](https://make.fun/bounty/news-image-20261205)
[![rank](https://make.fun/badge/news-image-20261205/haidildariell/news-image-20261205-v10/rank.svg)](https://make.fun/bounty/news-image-20261205)
[![reward](https://make.fun/badge/news-image-20261205/haidildariell/news-image-20261205-v10/reward.svg)](https://make.fun/bounty/news-image-20261205)

Bounty: https://make.fun/bounty/news-image-20261205

One image that sums up the world news of Saturday 5 December 2026, drawn as a
single broadsheet front page: twelve illustrated story cards with status chips,
a UTC timeline strip and a day-in-numbers strip.

Headlines drawn from the day as reported on 5 December 2026:

- Fort Hood, Texas: the US Army executes Nidal Hasan by firing squad, its first
  military execution since 1961; pronounced dead 1:17 p.m. CT (Reuters, AP, CNN).
- Fujian, China: a truck fire in a highway tunnel kills 26 people.
- Sarov, Russia: an explosion at a nuclear research centre kills five.
- Kyiv: a Russian strike on the Oasis shopping centre kills four.
- Strait of Hormuz: a US F-16 crashes; the pilot is rescued at sea.
- Reko Diq, Pakistan: separatists hold 30 hostages at the copper-gold mine.
- Red Sea: Saudi Arabia answers Houthi attacks; a tanker is hit near Fujairah.
- Space: China's Tianwen-2 samples asteroid Kamo'oalewa, the smallest body sampled.
- Zambia: generic lenacapavir, a twice-yearly HIV prevention shot, lands at
  about $40 a person a year for some 190,000 people.
- London: the MI6 chief warns of AI risks and calls for a crisis hotline.
- Munich: Eurovision legend Ralph Siegel dies at 81.
- United States: a rare FAA ground stop over a copper-to-fibre upgrade.

The program is Python 3 standard library only. It embeds its two fonts,
renders the page with its own rasteriser, and writes `/output/entry.png`
(a whole PNG, 1024 by 1024, under 1 MiB). Run it with:

    python3 main.py

It honours `MAKEFUN_OUTPUT_DIR` when set; otherwise it writes to `/output`
first and keeps a local copy beside itself on a best-effort basis.

## Facts and sources

Every story on the page happened, or was first reported, on Saturday
5 December 2026, and was checked against that day's reporting before it
was drawn: the Tianwen-2 asteroid sampling and the $40 lenacapavir
rollout (The News Observatory, 5 Dec 2026); the Fujian tunnel fire, the
Kyiv barrage, the MI6 chief's AI warning and the Saxony-Anhalt vote
(Daily Digest, 5 Dec 2026); the Waltz appointment and the Sarov
explosion (AP reports dated 5 Dec 2026); the Saudi response in the Red
Sea, the oil price cut and the Doha Forum (Open Chronicle, 5 Dec 2026);
the FAA ground stop and Ralph Siegel's death (informedclearly,
5 Dec 2026). Cards marked REPORTED rest on a single wire and are told
as reported.
