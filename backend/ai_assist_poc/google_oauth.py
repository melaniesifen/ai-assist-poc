from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlparse
from uuid import uuid4

from .config import Settings
from .google_docs import DOCS_SCOPE


@dataclass
class OAuthSession:
    state: str
    flow: object


class GoogleOAuthManager:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pending: dict[str, OAuthSession] = {}
        self._credentials: object | None = None

    @property
    def connected(self) -> bool:
        return self._credentials is not None

    def start(self) -> str:
        self._assert_configured()
        _allow_local_http_oauth(self._settings.google_redirect_uri)
        from google_auth_oauthlib.flow import Flow

        state = uuid4().hex
        flow = Flow.from_client_config(
            {
                "web": {
                    "client_id": self._settings.google_client_id,
                    "client_secret": self._settings.google_client_secret,
                    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                    "token_uri": "https://oauth2.googleapis.com/token",
                    "redirect_uris": [self._settings.google_redirect_uri],
                }
            },
            scopes=[DOCS_SCOPE],
            state=state,
            redirect_uri=self._settings.google_redirect_uri,
        )
        auth_url, _ = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
        )
        self._pending[state] = OAuthSession(state=state, flow=flow)
        return auth_url

    def finish(self, *, state: str, authorization_response: str) -> None:
        session = self._pending.pop(state, None)
        if session is None:
            raise ValueError("OAUTH_STATE_INVALID")
        flow = session.flow
        _allow_local_http_oauth(self._settings.google_redirect_uri)
        try:
            flow.fetch_token(authorization_response=authorization_response)
        except Exception as error:
            raise ValueError("OAUTH_TOKEN_EXCHANGE_FAILED") from error
        self._credentials = flow.credentials

    def credentials(self) -> object:
        if self._credentials is None:
            raise ValueError("GOOGLE_NOT_CONNECTED")
        return self._credentials

    def _assert_configured(self) -> None:
        if not self._settings.google_client_id or not self._settings.google_client_secret:
            raise ValueError("GOOGLE_OAUTH_NOT_CONFIGURED")


def _allow_local_http_oauth(redirect_uri: str) -> None:
    parsed = urlparse(redirect_uri)
    if parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1"}:
        os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")
