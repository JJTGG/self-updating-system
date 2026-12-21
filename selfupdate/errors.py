class UpdateError(Exception):
    """An intentionally sanitized public diagnostic."""
    def __init__(self, code: str, *, retryable: bool = False):
        super().__init__(code)
        self.code = code
        self.retryable = retryable
