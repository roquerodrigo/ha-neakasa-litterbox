"""API client for neakasa_litterbox."""

from .client import NeakasaApiClient
from .exceptions import (
    NeakasaApiClientAuthenticationError,
    NeakasaApiClientCommunicationError,
    NeakasaApiClientDeviceBusyError,
    NeakasaApiClientError,
    NeakasaApiClientSessionRejectedError,
    NeakasaApiClientSignInFailedError,
)

__all__ = [
    "NeakasaApiClient",
    "NeakasaApiClientAuthenticationError",
    "NeakasaApiClientCommunicationError",
    "NeakasaApiClientDeviceBusyError",
    "NeakasaApiClientError",
    "NeakasaApiClientSessionRejectedError",
    "NeakasaApiClientSignInFailedError",
]
