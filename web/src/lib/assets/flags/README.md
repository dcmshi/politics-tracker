# Flags

Shown to identify governments on an independent, non-commercial site. Flags only: no logos, wordmarks, signatures, or coats of arms on
their own. `src/lib/design/flags.ts` lists the files, and the About page prints its credits. Checked 2026-12-24.

| File | Drawing | Terms for the flag itself |
|---|---|---|
| `canada.svg` | [Flag of Canada (Pantone).svg](https://commons.wikimedia.org/wiki/File:Flag_of_Canada_(Pantone).svg), Wikimedia Commons; current drawing by MapGrid; public domain | [Canadian Heritage](https://www.canada.ca/en/canadian-heritage/services/commercial-use-symbols-canada.html): protected by the Trademarks Act against unauthorized commercial use |
| `ontario.svg` | [Flag of Ontario.svg](https://commons.wikimedia.org/wiki/File:Flag_of_Ontario.svg), Wikimedia Commons, by Kooma; public domain | Described and illustrated in the Schedule to the [Flag Act](https://www.ontario.ca/laws/statute/90f20), which sets no rule on use. The [King's Printer](https://www.ontario.ca/page/copyright-information) lets anyone reproduce text and images in statutes, accurately and with acknowledgement |

Both files are the originals with redundant markup removed; at 2400 by 1200 they draw the same pixels.

## Not included: City of Toronto

The City's terms conflict, so its flag needs the City's permission or the owner's decision first:

- [Principles adopted by Council in July 2000](https://www.toronto.ca/legdocs/2000/agendas/council/cc/cc000704/adm14rpt/cl005.pdf) cover the
  logo, coat of arms and official flag: "Unless permission is obtained from the City of Toronto, use of these identifiers by third parties is prohibited."
- The [City symbols page](https://www.toronto.ca/city-government/awards-tributes/tributes/city-of-toronto-symbols) asks for permission only for commercial uses.

Questions go to protocol@toronto.ca. To add the flag, put `toronto.svg` here and an entry in `src/lib/design/flags.ts`; every place that shows
flags follows.

## Adding a flag

Read the government's own terms first, use an accurate drawing with a licence, and record both here and in `flags.ts`.
