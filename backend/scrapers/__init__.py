"""Traffic-source scrapers used by the backend monitor."""


class ScraperError(RuntimeError):
    """Raised when a source cannot provide a trustworthy scrape result."""


class SourceSnapshot(list):
    """A scrape result that says whether it is a new observation of the source.

    A scraper returns ``fresh=False`` when it serves its own cache instead of
    polling the source. The monitor then skips reprocessing those records and,
    more importantly, does not count the poll as a new observation when it
    decides which incidents have disappeared from the feed.
    """

    def __init__(self, records, fresh=True, complete=True):
        super().__init__(records)
        self.fresh = fresh
        self.complete = complete
