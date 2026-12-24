"""The site for programs: a catalogue of its data, the summaries, llms.txt, the sitemap and robots.txt.

All of it is made from the JSON files the export has just written and from export/site.py, on
every run, so it cannot fall behind them. After `--only` it covers the pages not run again too.
"""

import json
from xml.sax.saxutils import escape

from export.config import LEVELS, NAMED_ITEMS_FULL
from export.site import FILES, PAGES, RULES, setting
from export.sources import SOURCES, licence_rows
from export.summaries import data_through, licence, licence_line, link, refs_in, source_key, summary

# llms-full.txt is every summary in one file. It names fewer items to stay under this, and is left out if that is not enough.
FULL_LIMIT = 600_000


def publish(static, write):
    """Write the files into the site's static folder. ``write(path, text)`` says "written" or "unchanged",
    and is given JSON as a dict."""
    data = {path: read(static, path) for path in PAGES if (static / "data" / f"{path}.json").exists()}
    texts = {name: summary(name, PAGES[name], page) for name, page in data.items()}
    loaded = max((page["meta"]["generated_at"] for page in data.values()), default="1970-01-01T00:00:00Z")
    files = catalogue(static, data, loaded)
    results = [write(static / "data" / "index.json", files)]
    results += [write(static / "summaries" / f"{name}.md", text) for name, text in texts.items()]
    for path in (static / "summaries").glob("*.md"):
        if path.stem not in texts:
            path.unlink()
            results.append("written")
    index = llms(files, texts)
    full = one_file(index, data)
    has_full = full is not None
    if full is not None:
        results.append(write(static / "llms-full.txt", full))
    else:
        (static / "llms-full.txt").unlink(missing_ok=True)
    results.append(write(static / "llms.txt", llms(files, texts, has_full)))
    results.append(write(static / "sitemap.xml", sitemap(data)))
    results.append(write(static / "robots.txt", robots()))
    return "written" if "written" in results else "unchanged"


def one_file(index, data):
    """Every summary in one text, naming as many items as fit. None when even the fewest do not."""
    for named in NAMED_ITEMS_FULL:
        texts = [summary(name, PAGES[name], page, named, terms=False) for name, page in data.items()]
        full = "\n\n---\n\n".join([index, *texts])
        if len(full.encode()) <= FULL_LIMIT:
            return full
    return None


def read(static, path):
    return json.loads((static / "data" / f"{path}.json").read_text(encoding="utf-8"))


# --- The catalogue -------------------------------------------------------------------


def catalogue(static, data, loaded):
    """data/index.json: every data file, or family of files, with what it holds and where it is from."""
    entries = [
        entry(static, loaded, name, page.title, page.about, name, [data[name]])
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


def entry(static, loaded, path, title, about, page, held, names=(), paths=None):
    sizes = [(static / "data" / f"{each}.json").stat().st_size for each in paths or [path]]
    refs = [ref for file in held for ref in refs_in(file)]
    schema = ".".join("any" if part.startswith("{") else part for part in path.split("/"))
    return {
        "path": f"/data/{path}.json",
        "title": title,
        "about": about,
        "page": PAGES[page].path if page else None,
        "summary": f"/summaries/{page}.md" if page else None,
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


def llms(files, summaries, has_full=False):
    """llms.txt, in the form of https://llmstxt.org: a title, a summary, then lists of links."""
    site, repository = setting("SITE_URL"), setting("REPOSITORY")
    pages = [
        f"- {link(PAGES[name].title, f'{site}/summaries/{name}.md')}: {PAGES[name].about}"
        for name in summaries
    ]
    data = [
        f"- {link(row['title'], site + row['path'])}: {row['about']} "
        + (
            f"{row['files']:,} {'file' if row['files'] == 1 else 'files'}, {size(row['bytes'])} in all."
            if row["names"]
            else f"{size(row['bytes'])}."
        )
        for row in files["files"]
    ]
    parts = [
        f"# {setting('SITE_NAME')}",
        f"> {setting('SITE_ABOUT')} {setting('SITE_INDEPENDENCE')}",
        "Every page of the site has a Markdown summary and a JSON data file, made together from the same database. Read a summary "
        "first; take the JSON when you need every row. If you quote a figure:",
        "\n".join(f"- {text}" for text in RULES),
        "## Summaries",
        "\n".join(pages),
        "## Data",
        "\n".join(
            [
                f"- {link('Catalogue', f'{site}/data/index.json')}: Every data file with its contents, governments, sources, licences, ways of "
                "counting, dates, size and JSON Schema. Start here.",
                *data,
            ]
        ),
        "A part of an address in {braces} varies. The catalogue says where its values are.",
        "## Licences",
        "The data belongs to its publishers. The catalogue gives the licence of each source; these are their terms in short.",
        "\n".join(licence_line(row) for row in files["licences"]),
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
    if has_full:
        parts += [
            "## Optional",
            f"- {link('All summaries in one file', f'{site}/llms-full.txt')}: This file and every summary.",
        ]
    return "\n\n".join(parts) + "\n"


def sitemap(data):
    site = setting("SITE_URL")
    rows = [
        (address, data[name]["meta"]["generated_at"][:10])
        for name in data
        for address in (f"{site}{PAGES[name].path}", f"{site}/summaries/{name}.md")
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
