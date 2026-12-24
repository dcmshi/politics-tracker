"""Pipeline that saves downloaded source files under readable paths."""

from pathlib import PurePosixPath
from urllib.parse import unquote, urlparse

from scrapy.pipelines.files import FilesPipeline


class RawFilesPipeline(FilesPipeline):
    """Store each file as <source>/<subdir>/<original file name>.

    Scrapy's default names files by URL hash, which is unreadable. Items must
    carry ``source`` and ``subdir`` alongside the standard ``file_urls``.
    """

    def file_path(self, request, response=None, info=None, *, item=None):
        name = PurePosixPath(unquote(urlparse(request.url).path)).name
        return f"{item['source']}/{item['subdir']}/{name}"
