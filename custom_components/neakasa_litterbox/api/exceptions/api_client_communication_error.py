"""Communication error raised by the API client."""

from .api_client_error import NeakasaApiClientError


class NeakasaApiClientCommunicationError(NeakasaApiClientError):
    """Exception to indicate a communication error."""
