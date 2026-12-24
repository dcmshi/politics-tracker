"""Scrapy settings shared by all spiders in this project."""

BOT_NAME = "tracker_scrapers"
SPIDER_MODULES = ["tracker_scrapers.spiders"]
NEWSPIDER_MODULE = "tracker_scrapers.spiders"

# Be a polite, identifiable-as-a-bot client. No personal contact details here.
USER_AGENT = "politics-tracker (public-data research bot)"
ROBOTSTXT_OBEY = True
DOWNLOAD_DELAY = 1.0  # ontario.ca robots.txt asks for Crawl-delay: 1
CONCURRENT_REQUESTS_PER_DOMAIN = 2
AUTOTHROTTLE_ENABLED = True
RETRY_TIMES = 3

# Source files are large (the Sunshine List CSV is ~50 MB, the JSON larger).
DOWNLOAD_TIMEOUT = 600
DOWNLOAD_WARNSIZE = 512 * 1024 * 1024
DOWNLOAD_MAXSIZE = 2 * 1024 * 1024 * 1024

# Raw files are stored unchanged under data/raw/<source>/...
ITEM_PIPELINES = {"tracker_scrapers.pipelines.RawFilesPipeline": 100}
FILES_STORE = "data/raw"
# A file already on disk is not fetched again within this many days. Published
# files carry their release date in the name, so a revised file is a new name.
FILES_EXPIRES = 365

# One line per downloaded file: source URL, saved path, checksum.
FEEDS = {
    "data/raw/_pulls/%(name)s-%(time)s.jsonl": {"format": "jsonlines"},
}

LOG_LEVEL = "INFO"
