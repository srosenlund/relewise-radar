# Relewise Radar design system

Derived from relewise.com (December 2026). Friendly, confident, product-led SaaS. Light only.

## Colors
- Blue (primary, brand, page frame, links, primary buttons): #3764E4. Hover #2B57D3. Light #759CFF.
- Ink (all headings and body text): #292929. Muted text: #5F6673.
- Surface: #FFFFFF. Page frame behind the surface: #3764E4.
- Ice (soft panels, large rounded background shapes): #E6EFFA. Ice light #F2F8FF. Ice dark #C7D7E9.
- Pink (active filter pill, highlights): #FFC0D7. Pink dark #FF9EC2.
- Yellow (highlighted words, attention): #FFD93B. Yellow light #FFF9E6.
- Green (positive, live status): #53CF78. Green light #E6F9E9. Green dark #3AB25E.
- Cream (neutral chips): #E0D5D5. Cream light #F5F2F2.
- Coral (warnings only): #EF6B51.

## Typography
- One family for everything: a wide geometric grotesque. Brand font is "Italian Plate No2 Expanded"; use "Archivo" at expanded width (wdth 125) as the open substitute.
- Headings: weight 700, tight tracking (-0.01em), ink colour. Brand headlines end words with a coloured full stop (blue, pink or yellow dot).
- Body: weight 400, 16-18px, line-height 1.5.
- Small labels: 13px weight 700.
- Numbers in tables and KPIs: tabular figures.

## Shape and layout
- The whole page is a white sheet with 16px radius, inset 24-32px inside a solid blue (#3764E4) frame. A slim blue top strip holds utility links in white.
- Buttons and filter chips are full pills: height 45px (chips 36px), radius 999px, 13-17px bold label. Primary = blue fill, white text, soft blue glow shadow. Secondary = white fill, 2px blue border, blue text.
- Cards: white, radius 16px, 1px #E6EFFA border, very soft shadow (0 6px 24px rgba(55,100,228,0.08)). No heavy borders, no dark mode.
- Large soft ice-blue blobs or fully rounded panels sit behind hero content.
- Segmented filters: a cream-light pill container holding white pills; the active pill is pink with blue text.
- Generous white space. Centered hero headings. Thin hairline dividers in ice dark.

## Tone
Plain, short, lower-case-friendly labels. No jargon, no exclamation marks.

## How this design was made
- Tokens (colours, type, pill shapes, the blue frame) were read from relewise.com's stylesheet.
- Layout references came from Mobbin: KPI rows and competitor rankings ([AirOps](https://mobbin.com/screens/a0c8e522-9ff7-4787-a203-648575e28504), [Searchable](https://mobbin.com/screens/02db680b-900c-4a72-90e5-92f420d9999f)), a threat summary ([Base44](https://mobbin.com/screens/4f6e9d49-580f-4f31-87ef-0c5aca53090a)) and a dated feed ([Sprig](https://mobbin.com/screens/82339a1b-18c2-46cf-b272-6651ac886856)).
- The Signals page follows the same tokens. Its layout references, also from Mobbin: account tables with signals ([Unify](https://mobbin.com/screens/4b86222c-061a-41e1-9a42-212c9b3569e5), [Rox](https://mobbin.com/screens/898f17c5-eded-44ae-a864-9a79def67761)), company insight with score and technologies ([Apollo](https://mobbin.com/screens/04c3f0ac-e56e-4a4b-a46d-0fbb505273e4)), hot, warm and cold leads ([QuickBooks](https://mobbin.com/screens/37269358-fba8-4b38-9e71-59019b71919d)) and a prospector list ([Pipedrive](https://mobbin.com/screens/b172e7c9-67fd-4dad-87c2-ed578e740601)).
- Stitch also generated a Signals screen from this file, in the same project and design system. The page in `app/signals/` has the same sections in the same order.
- Google Stitch generated the screen from this file (through the Stitch MCP server). The app in `app/` is that design wired to real data. The Stitch mock-up itself is not in the repo, because its example rows are invented news about real companies.
