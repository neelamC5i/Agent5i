class TeamsBotError(Exception):
    """Base error for Teams bot integration."""


class TeamsUserNotProvisionedError(TeamsBotError):
    def __init__(self, email: str):
        self.email = email
        super().__init__(f"No Agent5i account for {email}")


class TeamsUserNoAccessError(TeamsBotError):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class TeamsEmailMismatchError(TeamsBotError):
    def __init__(self, requested: str, actual: str):
        self.requested = requested
        self.actual = actual
        super().__init__(f"Email mismatch: requested {requested}, sender {actual}")


class BotFrameworkAuthError(TeamsBotError):
    pass
