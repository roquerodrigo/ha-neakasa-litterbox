"""Exception classes for the neakasa_litterbox API client."""

from .api_client_authentication_error import NeakasaApiClientAuthenticationError
from .api_client_communication_error import NeakasaApiClientCommunicationError
from .api_client_device_busy_error import NeakasaApiClientDeviceBusyError
from .api_client_error import NeakasaApiClientError
from .api_client_session_rejected_error import NeakasaApiClientSessionRejectedError
from .api_client_sign_in_failed_error import NeakasaApiClientSignInFailedError

__all__ = [
    "NeakasaApiClientAuthenticationError",
    "NeakasaApiClientCommunicationError",
    "NeakasaApiClientDeviceBusyError",
    "NeakasaApiClientError",
    "NeakasaApiClientSessionRejectedError",
    "NeakasaApiClientSignInFailedError",
]
