"""A file that was closed while something was still being worked out about it."""


class FileClosed(KeyError):
    """The recording is not open any more (a KeyError still: who catches that goes on as before). Work about it ends where
    it finds this out: a catch-all that lets one part of an answer fail alone passes it on, and the app answers 404."""
