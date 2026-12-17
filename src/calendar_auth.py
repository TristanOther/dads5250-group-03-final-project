"""Desktop consent is explicit. Server calls can only reuse or refresh a token."""

import json
import logging
from pathlib import Path
from tempfile import NamedTemporaryFile

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

DIRECTORY = Path.home() / ".dads5250"
SCOPES = ["https://www.googleapis.com/auth/calendar.freebusy"]


class AuthenticationError(Exception):
    """Only fixed, public messages may cross the authentication boundary."""


def _save(credentials):
    if (not credentials.valid or not credentials.refresh_token
            or credentials.scopes != SCOPES
            or credentials.granted_scopes not in (None, SCOPES)):
        raise ValueError("Unexpected grant")
    output = NamedTemporaryFile(dir=DIRECTORY, delete=False)
    temporary = Path(output.name)
    try:
        with output:
            output.write(credentials.to_json().encode())
        temporary.replace(DIRECTORY / "token.json")
    finally:
        temporary.unlink(missing_ok=True)


def get_credentials(*, interactive=False):
    try:
        try:
            config = json.loads((DIRECTORY / "credentials.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise AuthenticationError("Desktop credentials.json is missing.") from None
        desktop = config["installed"]
        if interactive:
            flow = InstalledAppFlow.from_client_config(config, SCOPES)
            credentials = flow.run_local_server(
                host="127.0.0.1", port=0, prompt="consent",
                authorization_prompt_message="Complete Google sign-in in your browser.",
            )
            _save(credentials)
            return credentials

        data = json.loads((DIRECTORY / "token.json").read_text(encoding="utf-8"))
        if data.get("scopes") != SCOPES or data["client_id"] != desktop["client_id"]:
            raise ValueError("Unexpected token")
        credentials = Credentials.from_authorized_user_info(data, SCOPES)
        if not credentials.valid:
            credentials.refresh(Request())
            _save(credentials)
        return credentials
    except AuthenticationError:
        raise
    except Exception:
        # OAuth exceptions can contain response bodies or callback URLs.
        pass
    raise AuthenticationError("Check Desktop credentials and run python -m src.calendar_auth.")


def main():
    # The local OAuth callback can include an authorization code in access logs.
    logging.disable(logging.CRITICAL)
    try:
        get_credentials(interactive=True)
    except AuthenticationError as error:
        raise SystemExit(str(error)) from None
    print("Google Calendar authentication succeeded.")


if __name__ == "__main__":
    main()
