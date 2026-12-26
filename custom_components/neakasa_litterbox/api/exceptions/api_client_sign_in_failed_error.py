"""Sign-in-failed error raised by the API client."""

from .api_client_error import NeakasaApiClientError


class NeakasaApiClientSignInFailedError(NeakasaApiClientError):
    """
    A sign-in was attempted and left no usable session, for a fault of the cloud.

    Trying again at once would only add sign-ins, and the account can be locked by
    too many of them.
    """
