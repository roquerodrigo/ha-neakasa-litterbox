"""Authentication error raised by the API client."""

from .api_client_error import NeakasaApiClientError


class NeakasaApiClientAuthenticationError(NeakasaApiClientError):
    """The cloud refused to sign in with the email and the password."""
