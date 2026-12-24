"""Groups of JSON files that depend on what is in the database, such as one per organization.

A bundle is a function that takes the Database and returns {path: page}. The path is
relative to the bundle's own folder and has no extension. export/__main__.py adds "meta"
to every page, and deletes files in the folder that the bundle no longer makes.

Each page's shape is export/schemas/<bundle>-<kind>.schema.json; SCHEMAS says which file has which.
"""

from export.bundles.accountability import accountability
from export.bundles.explore import explore

BUNDLES = {"explore": explore, "accountability": accountability}

# Pattern of a file's path -> its schema. The first match counts.
SCHEMAS = [
    (r"explore/index", "explore-index"),
    (r"explore/\w+/index", "explore-level"),
    (r"explore/\w+/years/.+", "explore-year"),
    (r"explore/\w+/organizations/.+", "explore-organization"),
    (r"explore/\w+/separate/.+", "explore-separate"),
    (r"accountability/governments", "accountability-governments"),
    (r"accountability/signals", "accountability-signals"),
    (r"accountability/money-votes/\w+", "accountability-money-votes"),
    (r"accountability/ridings", "accountability-ridings"),
]
