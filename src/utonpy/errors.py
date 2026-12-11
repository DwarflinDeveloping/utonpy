"""Exceptions raised by utonpy."""


class UtonpyError(Exception):
    """Base class for all errors raised by this package."""


class RejectedError(UtonpyError):
    """The server did not accept the request.

    The API answers rejected requests with an empty ``200`` body instead of an
    error status: a wrong ``Origin``, an unknown or missing cookie ID, or
    invalid fields all look the same from the outside.
    """


class ChangeFailed(UtonpyError):
    """A name or cookie ID change was refused; ``code`` is the server's error code."""

    def __init__(self, what: str, code: int, wait_seconds: int | None = None):
        self.what = what
        self.code = code
        self.wait_seconds = wait_seconds
        detail = f"{what} change failed with error {code}"
        if wait_seconds:
            detail += f" (try again in {wait_seconds} s)"
        super().__init__(detail)
