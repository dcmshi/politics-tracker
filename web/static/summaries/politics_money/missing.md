# What is missing

> Part of “Money in politics”: Contributions to federal parties and candidates and in Toronto’s 2018 election, what the public pays towards parties, and who lobbies whom in Toronto.

Canada Public Money Tracker. This is an independent, non-commercial project, not affiliated with or endorsed by any government. Its figures come from published open data.

- Page: https://public-money-tracker.onrender.com/money-in-politics/
- Summary of the page and its other sections: https://public-money-tracker.onrender.com/summaries/politics_money.md
- Data (JSON): `missing` in https://public-money-tracker.onrender.com/data/politics_money.json
- Loaded from the publishers: 2026-12-25T16:44:24Z

## Before you use these figures

- Never add the federal, Ontario and Toronto figures together: money one government passes to another is counted by both. Only the figure for all governments together, on the overview page, takes the transfers out.
- Never add contracts or grants to spending. They are commitments at their full value, which can be paid out over many years.
- Compare two figures only when they are counted the same way. Quote each with its “counted as” and its period.
- A signal under “Worth a closer look” is a prompt for a closer look, not proof of waste or wrongdoing.
- Do not work out a change across a break in a series, or from a period marked as incomplete or not finished.

“—” means not published or not known, never zero.

## What is missing

| Source | Government | Status | What happened |
| --- | --- | --- | --- |
| Lobbying registry of Canada (lobbycanada.gc.ca): registrations and monthly communication reports | Federal | blocked | The Commissioner publishes both as weekly files under its own open data licence, and Open Canada lists them. robots.txt allows the files, but the site's firewall answers our spider with HTTP 403. With the owner's approval a real browser asked for the four files twice on 2026-12-25; each time the site showed a check for robots ("Just a moment...") in place of the file. We do not try to get around such a check. Contacts between lobbyists and federal officials are therefore missing. |
| Elections Ontario: political contributions since 2014 | Ontario | blocked | Elections Ontario offers the data as bulk files, but the terms of use of its sites forbid copying data with scripts and republishing it without written consent. The source is switched off and none of its data is kept. |
| Toronto election campaign contributions, elections other than 2018 | Toronto | partial | The open-data portal has the 2018 election only. It is where the portal's robots.txt forbids fetching, so with the owner's approval of 2026-12-25 it was fetched with a real browser (2 files), and it is loaded. The City's search of campaign finances, for other elections, is on a server that refuses every scripted request (secure.toronto.ca, HTTP 403). |
| Ontario lobbyists registry | Ontario | partial | No file is offered, so the public search is read page by page. The list of active registrations is complete and equals the number the registry reports (4,165). Reading each one in full takes about 16 hours the first time, so the subjects and targets are still missing for nearly all. The office publishes no meetings. |
| Toronto Integrity Commissioner and Lobbyist Registrar: reports on members and lobbyists | Toronto | not built | Reports go to City Council through its meeting system, which refuses scripts. Conflicts of interest that members declared since 2007 are on the open data portal and are saved (council_declared_interests); there is no register of gifts. |
| Federal campaign spending and party finances beyond contributions | Federal | not built | Elections Canada's bulk files cover contributions only. Expenses, transfers and third-party advertisers are in a search form and in PDFs. |
