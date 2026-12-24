"""One function per JSON file. Each takes the Database and returns everything but "meta".

PAGES makes <page>.json. LISTS makes <page>/<name>.json: long lists the site fetches only when
a reader opens one, returned as {name: content}.
"""

from functools import partial

from export.pages.about import about
from export.pages.contracts import contracts
from export.pages.flags import flags
from export.pages.infrastructure import infrastructure, project_lists
from export.pages.levels import level_page
from export.pages.overview import overview
from export.pages.politicians import politicians
from export.pages.sectors import sectors

PAGES = {
    "overview": overview,
    "federal": partial(level_page, level="federal"),
    "ontario": partial(level_page, level="ontario"),
    "toronto": partial(level_page, level="toronto"),
    "sectors": sectors,
    "contracts": contracts,
    "politicians": politicians,
    "flags": flags,
    "infrastructure": infrastructure,
    "about": about,
}
LISTS = {"infrastructure": project_lists}
