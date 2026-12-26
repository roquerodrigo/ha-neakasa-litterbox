"""Device-busy error raised by the API client."""

from .api_client_error import NeakasaApiClientError


class NeakasaApiClientDeviceBusyError(NeakasaApiClientError):
    """The litter box is in the middle of a cycle and does not tell its status."""
