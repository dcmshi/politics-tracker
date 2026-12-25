"""The site for programs: a catalogue of its data, the summaries, llms.txt, the sitemap and robots.txt.

All of it is made from the JSON files the export has just written and from export/site.py, on
every run, so it cannot fall behind them. After `--only` it covers the pages not run again too.
What each file is for, and how to use it, is in docs/data-access.md.
"""

import json
from xml.sax.saxutils import escape

from export.config import LEVELS
from export.site import FILES, PAGES, RULES, setting
from export.sources import SOURCES, licence_rows
from export.summaries import (
    brief,
    data_through,
    documents,
    joined,
    licence,
    link,
    refs_in,
    source_key,
)

GUIDE = "docs/data-access.md"  # in the repository


def publish(static, write):
    """Write the files into the site's static folder. ``write(path, text)`` says "written" or "unchanged",
    and is given JSON as a dict."""
    data = {path: read(static, path) for path in PAGES if (static / "data" / f"{path}.json").exists()}
    texts, parts = {}, {}
    for name, page in data.items():
        found, parts[name] = documents(name, PAGES[name], page)
        texts |= found
    loaded = max((page["meta"]["generated_at"] for page in data.values()), default="1970-01-01T00:00:00Z")
    files = catalogue(static, data, loaded, parts)
    results = [write(static / "data" / "index.json", files)]
    results += [write(static / "summaries" / f"{name}.md", text) for name, text in texts.items()]
    results += ["written" for _ in clear(static / "summaries", texts)]
    results.append(write(static / "llms.txt", llms(files, parts)))
    results.append(write(static / "llms-full.txt", overview(data, parts)))
    results.append(write(static / "sitemap.xml", sitemap(data, texts)))
    results.append(write(static / "robots.txt", robots()))
    return "written" if "written" in results else "unchanged"


def clear(folder, kept):
    """Delete the summaries of an earlier run that this one did not write, and the folders left empty."""
    stale = [path for path in folder.rglob("*.md") if path.relative_to(folder).as_posix()[:-3] not in kept]
    for path in stale:
        path.unlink()
    for path in folder.iterdir() if folder.exists() else ():
        if path.is_dir() and not any(path.iterdir()):
            path.rmdir()
    return stale


def read(static, path):
    return json.loads((static / "data" / f"{path}.json").read_text(encoding="utf-8"))


# --- The catalogue -------------------------------------------------------------------


def catalogue(static, data, loaded, parts):
    """data/index.json: every data file, or family of files, with what it holds and where it is from."""
    entries = [
        entry(static, loaded, name, page.title, page.about, name, [data[name]], parts=parts[name])
        for name, page in PAGES.items()
        if name in data
    ]
    for family in FILES:
        paths = paths_of(static, family.path)
        if not paths:
            continue
        held = [read(static, path) for path in paths]
        if family.described_in:
            held += [
                {"level": index["level"], "steps": index["steps"], "record_kinds": index["record_kinds"]}
                for path in paths_of(static, family.described_in)
                for index in [read(static, path)]
                if index["level"] in {file["level"] for file in held}
            ]
        entries.append(
            entry(
                static,
                loaded,
                family.path,
                family.title,
                family.about,
                family.page,
                held,
                family.names,
                paths,
            )
        )
    return {
        "meta": {
            "schema_version": 1,
            "generated_at": loaded,
            "is_sample": False,
        },
        "name": setting("SITE_NAME"),
        "about": f"{setting('SITE_ABOUT')} {setting('SITE_INDEPENDENCE')}",
        "site": setting("SITE_URL"),
        "repository": setting("REPOSITORY"),
        "rules": list(RULES),
        "licences": licence_rows({source["licence"] for each in entries for source in each["sources"]}),
        "files": entries,
    }


def paths_of(static, pattern):
    """The files of a family that exist, without ".json"."""
    root = static / "data"
    glob = "/".join("*" if part.startswith("{") else part for part in pattern.split("/"))
    return sorted(path.relative_to(root).as_posix()[:-5] for path in root.glob(f"{glob}.json"))


def entry(static, loaded, path, title, about, page, held, names=(), paths=None, parts=()):
    sizes = [(static / "data" / f"{each}.json").stat().st_size for each in paths or [path]]
    refs = [ref for file in held for ref in refs_in(file)]
    schema = ".".join("any" if part.startswith("{") else part for part in path.split("/"))
    return {
        "path": f"/data/{path}.json",
        "title": title,
        "about": about,
        "page": PAGES[page].path if page else None,
        "summary": f"/summaries/{page}.md" if page else None,
        "summary_parts": [
            {"title": part.title, "path": f"/summaries/{page}/{part.name}.md"} for part in parts
        ],
        "schema": f"/schema/{schema}.schema.json",
        "names": [{"name": name, "values": values} for name, values in names],
        "levels": levels_in(held, refs),
        "data_through": max(filter(None, (data_through(file, loaded) for file in held)), default=None),
        "sources": sources_of(refs, held),
        "files": len(sizes),
        "bytes": sum(sizes),
        "largest_bytes": max(sizes),
    }


def sources_of(refs, held):
    """Each source once, with every way the file counts its money."""
    found = {}
    for ref in refs:
        row = found.setdefault(
            (ref["name"], ref["url"]),
            {
                "key": source_key(ref),
                "name": ref["name"],
                "url": ref["url"],
                "licence": licence(ref),
                "covers": ref["covers"],
                "data_through": ref["as_of"],
                "counted_as": [],
            },
        )
        row["data_through"] = max(filter(None, [row["data_through"], ref["as_of"]]), default=None)
        if ref["basis"] and ref["basis"]["label"] not in row["counted_as"]:
            row["counted_as"].append(ref["basis"]["label"])
    # The About page lists every source as a row of its own table.
    for file in held:
        for row in file.get("sources") or []:
            if "counted_as" in row:
                found[row["name"], row["url"]] = {
                    "key": row["source"],
                    **{key: row[key] for key in ("name", "url", "licence", "covers", "data_through")},
                    "counted_as": [row["counted_as"]] if row["counted_as"] else [],
                }
    return list(found.values())


def levels_in(held, refs):
    """The governments a file is about: those its rows name, and those its sources belong to."""
    found = {SOURCES[key]["level"] for ref in refs if (key := source_key(ref))}

    def walk(value):
        if isinstance(value, dict):
            if isinstance(value.get("level"), str):
                found.add(value["level"])
            value = value.values()
        elif not isinstance(value, list):
            return
        for part in value:
            if isinstance(part, dict | list):
                walk(part)

    walk(held)
    return [level for level in LEVELS if level in found]


# --- Text files ------------------------------------------------------------------------


def size(count):
    return f"{count / 1e6:.1f} MB" if count >= 1e6 else f"{max(1, round(count / 1e3))} KB"


def llms(files, parts):
    """llms.txt, in the form of https://llmstxt.org: a title, a summary, then lists of links, by what a reader wants to do."""
    site, repository = setting("SITE_URL"), setting("REPOSITORY")
    guide = f"{repository}/blob/main/{GUIDE}"

    def page_line(name):
        split = f" In {len(parts[name])} files, listed in it." if parts[name] else ""
        return f"- {link(PAGES[name].title, f'{site}/summaries/{name}.md')}: {PAGES[name].about}{split}"

    def file_line(row):
        held = (
            f"{row['files']:,} {'file' if row['files'] == 1 else 'files'}, {size(row['bytes'])} in all."
            if row["names"]
            else f"{size(row['bytes'])}."
        )
        return f"- {link(row['title'], site + row['path'])}: {row['about']} {held}"

    own = {f"/data/{name}.json" for name in PAGES}
    return joined(
        [
            f"# {setting('SITE_NAME')}",
            f"> {setting('SITE_ABOUT')} {setting('SITE_INDEPENDENCE')}",
            "To answer a question, open the summary of the page it belongs to: plain Markdown, every figure with its period, how it is counted "
            "and its source. For what each page finds in one read, open the overview. For rows to work with, take the JSON. If you quote a figure:",
            "\n".join(f"- {text}" for text in RULES),
            "## Find a figure",
            "\n".join(
                [
                    f"- {link('Overview of every page', f'{site}/llms-full.txt')}: Each page's finding, main figures and sections, and the ways of "
                    "counting, in one file.",
                    *(page_line(name) for name in parts),
                ]
            ),
            "## Take the data",
            "\n".join(
                [
                    f"- {link('Catalogue', f'{site}/data/index.json')}: Every data file with its contents, governments, sources, licences, ways of "
                    "counting, dates, size and JSON Schema. Start here.",
                    f"- {link('Guide to the files', guide)}: What each file is, address patterns, the catalogue's fields, and examples with curl "
                    "and Python.",
                ]
            ),
            f"The JSON of a page is at {site}/data/<page>.json, with the name of its summary: `overview`, `contracts` and so on. Its JSON Schema is at "
            f"{site}/schema/<page>.schema.json. Lists too long for a page have files of their own. A part of an address in {{braces}} varies; the "
            "catalogue says where its values are.",
            "\n".join(file_line(row) for row in files["files"] if row["path"] not in own),
            "## Cite it",
            "\n".join(
                [
                    f"- {link('How to cite', f'{guide}#cite-a-figure')}: Name the publisher's source, the period and how the figure is counted, "
                    f"then “via {setting('SITE_NAME')}” with a link to the page.",
                    f"- {link('Ways of counting', f'{site}/summaries/{part_with(parts, "about", "counting")}.md')}: Why two totals for one government and "
                    "year can both be right.",
                    f"- {link('Licences', f'{site}/summaries/{part_with(parts, "about", "licences")}.md')}: The data belongs to its publishers. The terms of each "
                    "in short; some allow only non-commercial use. The catalogue names the licence of each source.",
                ]
            ),
            "## Contribute",
            "\n".join(
                [
                    f"- {link('Code', repository)}: Spiders, loaders, export and site.",
                    f"- {link('AGENTS.md', f'{repository}/blob/main/AGENTS.md')}: Commands, rules and recipes for coding agents.",
                    f"- {link('CONTRIBUTING.md', f'{repository}/blob/main/CONTRIBUTING.md')}: How to report a wrong figure or add a source.",
                    f"- {link('Issues', f'{repository}/issues')}: Wrong figures and new sources.",
                ]
            ),
        ]
    )


def part_with(parts, page, section):
    """The summary that holds a section: the section's own file if the page is split."""
    return next((f"{page}/{part.name}" for part in parts.get(page, ()) if part.name == section), page)


def overview(data, parts):
    """llms-full.txt: what every page finds, in one file of a few lines each. See config.OVERVIEW_LIMIT."""
    site = setting("SITE_URL")
    counting = [
        f"- {row['basis']['label'][:1].upper()}{row['basis']['label'][1:]}: {row['basis']['definition']}"
        for row in {
            row["basis"]["label"]: row
            for group in (data.get("about") or {}).get("counting") or []
            for row in [*group["ways"], *group["other_measures"]]
        }.values()
    ]
    return joined(
        [
            f"# {setting('SITE_NAME')}: every page in brief",
            f"> {setting('SITE_ABOUT')} {setting('SITE_INDEPENDENCE')}",
            "What each page finds, its main figures and its sections. The tables, sources and cautions of a page are in its summary, and all of its "
            f"rows in its data file. The index of everything is {site}/llms.txt.",
            "## Before you use these figures",
            "\n".join(f"- {text}" for text in RULES),
            *(
                [
                    "## Ways of counting",
                    "Two figures for one government and year can both be right. These are the names used after “counted as”.",
                    "\n".join(counting),
                ]
                if counting
                else []
            ),
            *(text for name, page in data.items() for text in brief(name, PAGES[name], page, parts[name])),
        ]
    )


def sitemap(data, texts):
    site = setting("SITE_URL")
    rows = []
    for name in data:
        day = data[name]["meta"]["generated_at"][:10]
        rows.append((f"{site}{PAGES[name].path}", day))
        rows += [
            (f"{site}/summaries/{text}.md", day)
            for text in texts
            if text == name or text.startswith(f"{name}/")
        ]
    urls = "".join(
        f"\t<url><loc>{escape(address)}</loc><lastmod>{day}</lastmod></url>\n" for address, day in rows
    )
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n'


def robots():
    return (
        "# Everything may be read, by people and programs. For programs: /llms.txt\n"
        f"User-agent: *\nAllow: /\n\nSitemap: {setting('SITE_URL')}/sitemap.xml\n"
    )
