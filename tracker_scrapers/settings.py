"""Scrapy settings shared by all spiders in this project."""

BOT_NAME = "tracker_scrapers"
SPIDER_MODULES = ["tracker_scrapers.spiders"]
NEWSPIDER_MODULE = "tracker_scrapers.spiders"

# Be a polite, identifiable-as-a-bot client. No personal contact details here.
USER_AGENT = "politics-tracker (public-data research bot)"
ROBOTSTXT_OBEY = True
DOWNLOAD_DELAY = 1.0
CONCURRENT_REQUESTS_PER_DOMAIN = 2
RETRY_TIMES = 3
# Files of one page waiting for the same site at a time. Kept low so that a run
# can stop at once when a site begins to refuse them (FIREWALL_LIMIT in pipelines.py).
CONCURRENT_ITEMS = 4

# Delays each site asks for in its robots.txt (Scrapy does not read
# Crawl-delay by itself).
DOWNLOAD_SLOTS = {
    "open.canada.ca": {"delay": 20, "concurrency": 1},
    "data.ontario.ca": {"delay": 10, "concurrency": 1},
    "www.cihi.ca": {"delay": 10, "concurrency": 1},
    "publications.gc.ca": {"delay": 20, "concurrency": 1},
    "www150.statcan.gc.ca": {"delay": 2, "concurrency": 1},
    # These ask for nothing; the delays are ours, for small public offices.
    "www.elections.ca": {"delay": 10, "concurrency": 1},
    "finances.elections.on.ca": {"delay": 12, "concurrency": 1},
    "www.metrolinx.com": {"delay": 12, "concurrency": 1},
    "assets.metrolinx.com": {"delay": 12, "concurrency": 1},
    "www.ttc.ca": {"delay": 12, "concurrency": 1},
    "cdn.ttc.ca": {"delay": 12, "concurrency": 1},
    "www.ontariohealth.ca": {"delay": 12, "concurrency": 1},
    "www.ethicscanada.ca": {"delay": 8, "concurrency": 1},
    "lobbyist.oico.on.ca": {"delay": 6, "concurrency": 1},
}

# Source files are large. Anything of 200 MB or more is streamed to disk by
# StreamFilesPipeline; below that Scrapy holds the file in memory.
DOWNLOAD_TIMEOUT = 900
DOWNLOAD_WARNSIZE = 300 * 1024 * 1024
DOWNLOAD_MAXSIZE = 1024 * 1024 * 1024

# Raw files are stored unchanged under data/raw/<spider>/<name>/.
ITEM_PIPELINES = {
    "tracker_scrapers.pipelines.RawFilesPipeline": 100,
    "tracker_scrapers.pipelines.StreamFilesPipeline": 200,
    "tracker_scrapers.pipelines.PageFilesPipeline": 300,
    "tracker_scrapers.pipelines.PullReportPipeline": 900,
}
FILES_STORE = "data/raw"
# The federal portal's file links redirect to the storage host that has the file.
MEDIA_ALLOW_REDIRECTS = True
# Files are fetched again only when the publisher changes them (see FileState in
# pipelines.py). For a file whose publisher gives no way to tell, it is fetched
# again once the copy on disk is this many days old.
FILES_EXPIRES = 20
# Hosts whose ETag and Last-Modified say when the page was generated, not when it
# changed. They are ignored, so files from these hosts go by age.
UNRELIABLE_VALIDATOR_HOSTS = ["www.ola.org"]

# One line per file: source URL, saved path, checksum.
FEEDS = {
    "data/raw/_pulls/%(name)s-%(time)s.jsonl": {"format": "jsonlines"},
}

LOG_LEVEL = "INFO"
