"""Session-rejected error raised by the API client."""

from .api_client_error import NeakasaApiClientError


class NeakasaApiClientSessionRejectedError(NeakasaApiClientError):
    """
    The cloud rejected the session of a request, which says nothing of the password.

    It drops the session when the account signs in elsewhere, such as in the mobile
    app, and it also answers its own faults with codes of this kind (1001,
    ``SystemError``). Only a new sign-in tells whether the credentials still work.
    """
