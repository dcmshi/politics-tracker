"""One function per JSON file. Each takes the Database and returns everything but "meta".

PAGES makes <page>.json. LISTS makes the files in the folder <page>/, which the site fetches only
when a reader gets to them, returned as {path in the folder: content}. The shape of every file is
in web/src/lib/data/types.ts.
"""

from functools import partial

from export.config import LEVELS
from export.pages.about import about
from export.pages.contracts import contract_lists, contracts
from export.pages.explore import explore, explorer_files
from export.pages.finance_sections import federal_lists, ontario_lists
from export.pages.finances import finances_page
from export.pages.flags import flags
from export.pages.governments import governments
from export.pages.health import health
from export.pages.infrastructure import infrastructure, project_lists
from export.pages.levels import level_page
from export.pages.overview import overview
from export.pages.politicians import politician_lists, politicians
from export.pages.politics_money import politics_lists, politics_money
from export.pages.ridings import ridings
from export.pages.sectors import sectors
from export.pages.transit_funds import transport_lists
from export.pages.transport import transportation
from export.pages.votes import vote_files, votes

PAGES = {
    "overview": overview,
    **{level: partial(level_page, level=level) for level in LEVELS},
    **{f"{level}_finances": partial(finances_page, level=level) for level in LEVELS},
    "explore": explore,
    "sectors": sectors,
    "contracts": contracts,
    "infrastructure": infrastructure,
    "transportation": transportation,
    "health": health,
    "flags": flags,
    "politicians": politicians,
    "politics_money": politics_money,
    "votes": votes,
    "ridings": ridings,
    "about": about,
    # Not a page: the bands behind lines over time, on any page.
    "governments": governments,
}
LISTS = {
    "contracts": contract_lists,
    "federal_finances": federal_lists,
    "ontario": ontario_lists,
    "politicians": politician_lists,
    "politics_money": politics_lists,
    "explore": explorer_files,
    "infrastructure": project_lists,
    "transportation": transport_lists,
    "votes": vote_files,
}
