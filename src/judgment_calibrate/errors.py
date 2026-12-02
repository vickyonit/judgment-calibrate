"""Exceptions that map to CLI exit codes."""


class UsageError(Exception):
    """Bad input or config. Exit code 2."""


class InsufficientData(Exception):
    """Not enough data to make a recommendation. Exit code 3."""


class ProviderFailure(Exception):
    """The run ended with cases unscored after retries. Exit code 4."""


class SpendCapReached(Exception):
    """A spend cap stopped the run. Exit code 5."""
