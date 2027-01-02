"""A file that was closed while something was still being worked out about it."""


class FileClosed(KeyError):
    """The recording is not open any more (a KeyError still: who catches that goes on as before). Work about it ends where
    it finds this out: a catch-all that lets one part of an answer fail alone passes it on, and the app answers 404."""


class OpenRuns(dict):
    """The open recordings by their id. One that is asked for after it was closed is said so, wherever it is asked: a request that was let in
    while its file was open finds out in the middle of its work."""

    def __missing__(self, run_id):
        raise FileClosed(run_id)
