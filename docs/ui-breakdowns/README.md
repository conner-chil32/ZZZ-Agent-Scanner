# UI breakdowns

How the four Agent Scanner styles are built, in case you want to use one for something of your own.

**[Open the interactive pages](https://conner-chil32.github.io/ZZZ-Agent-Scanner/ui-breakdowns/)**

Each style has a page with a labeled screen, colors you can click to copy, working controls, a small demo and a stylesheet to take. To use them offline, download the project and open `docs/ui-breakdowns/index.html`.

The short version of each style is below. The fonts are Barlow Condensed, Montserrat and DM Mono, all free on Google Fonts. Olive Drab uses Tahoma in place of Montserrat.

## Cover Story

A magazine page. One diagonal slash, one strong red and very large italic headlines.

![Cover Story dashboard](images/cover-dash.webp)

| Color | Dark mode | Light mode |
| --- | --- | --- |
| Page | `#201e1e` | `#efece1` |
| Panel | `#302c2c` | `#fffcf3` |
| Rules | `#493c3b` | `#dbd2c5` |
| Text | `#fff6e6` | `#181719` |
| Soft text | `#d3c3b8` | `#594e49` |
| Red for words | `#ff8478` | `#b51c2b` |
| Red for shapes | `#c51c33` | `#c51c33` |

- Keep red for the slash, the main button and the chosen entry.
- Make one thing on the page huge, such as the count.
- Divide lists with lines, not boxes.

More screens: [while scanning](images/cover-live.webp), [build](images/cover-build.webp), [review](images/cover-review.webp), [activity](images/cover-activity.webp), [settings](images/cover-settings.webp), [light mode](images/cover-light.webp). Interactive page: [Cover Story](https://conner-chil32.github.io/ZZZ-Agent-Scanner/ui-breakdowns/cover-story.html).

## Random Play

A video rental shop. Tapes on wooden shelves, and a deck whose reels turn while the app works.

![Random Play dashboard](images/random-dash.webp)

| Color | Dark mode | Light mode |
| --- | --- | --- |
| Page | `#211f22` | `#fff0d2` |
| Panel | `#302e33` | `#fffbf2` |
| Quiet buttons | `#4a4048` | `#ebd1ac` |
| Text | `#fff1ce` | `#211f22` |
| Soft text | `#dbcaba` | `#624935` |
| Orange for words | `#ffac49` | `#933c00` |
| Pink | `#ffadca` | `#ffadca` |
| Label cream | `#fff1ce` | `#fff1ce` |

- Make every part an object from the shop, and make it do something.
- Move things only while the app is working.
- Keep one loud area and leave the rest calm.

More screens: [while scanning](images/random-live.webp), [build](images/random-build.webp), [review](images/random-review.webp), [activity](images/random-activity.webp), [settings](images/random-settings.webp), [light mode](images/random-light.webp). Interactive page: [Random Play](https://conner-chil32.github.io/ZZZ-Agent-Scanner/ui-breakdowns/random-play.html).

## Night Signal

A control room at night. Thin outlines, a faint grid and one bright cyan.

![Night Signal dashboard](images/night-dash.webp)

| Color | Dark mode | Light mode |
| --- | --- | --- |
| Page | `#091418` | `#e3f2f2` |
| Panel | `#102329` | `#f8ffff` |
| Outlines | `#25464e` | `#bdd9db` |
| Text | `#edfffd` | `#112830` |
| Soft text | `#a6c4ca` | `#375b64` |
| Signal | `#70f8eb` | `#00665e` |
| Flag | `#ff9090` | `#c51c33` |

- Light up only what is live, chosen or ready to press.
- Give each state its own brightness, so it reads without color.
- Use outlines for depth, never glow or shadow.

More screens: [while scanning](images/night-live.webp), [build](images/night-build.webp), [review](images/night-review.webp), [activity](images/night-activity.webp), [settings](images/night-settings.webp), [light mode](images/night-light.webp). Interactive page: [Night Signal](https://conner-chil32.github.io/ZZZ-Agent-Scanner/ui-breakdowns/night-signal.html).

## Olive Drab

An early 2000s PC game client. Flat olive, one-pixel edges and small plain text.

![Olive Drab dashboard](images/olive-dash.webp)

| Color | Dark mode | Light mode |
| --- | --- | --- |
| Page | `#4c5844` | `#c9d1bf` |
| Lists and fields | `#3e4637` | `#e2e8da` |
| Lines | `#62705a` | `#a9b59c` |
| Text | `#f4f7ef` | `#1f251a` |
| Soft text | `#c3cbb8` | `#465040` |
| Yellow | `#dccb5c` | `#5f5300` |
| Flag | `#ffb98c` | `#96121f` |

- Draw every edge as two lines: light on top and left, dark on bottom and right.
- Yellow means on, open or chosen.
- Prefer one dense list with details beside it.

More screens: [while scanning](images/olive-live.webp), [build](images/olive-build.webp), [review](images/olive-review.webp), [activity](images/olive-activity.webp), [settings](images/olive-settings.webp), [light mode](images/olive-light.webp). Interactive page: [Olive Drab](https://conner-chil32.github.io/ZZZ-Agent-Scanner/ui-breakdowns/olive-drab.html).

## Before you reuse one

The character and item art in the screenshots is © miHoYo / HoYoverse and isn't part of any style, so leave it out of your own project. All the data shown is example data.
