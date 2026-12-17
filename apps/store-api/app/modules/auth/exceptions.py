import uuid


class InvalidCredentials(Exception):
    def __init__(self) -> None:
        super().__init__("invalid credentials")


class UserAlreadyExists(Exception):
    def __init__(self, email: str) -> None:
        self.email = email
        super().__init__(f"user {email} already exists")


class UserNotFound(Exception):
    def __init__(self, user_id: uuid.UUID) -> None:
        self.user_id = user_id
        super().__init__(f"user {user_id} not found")


class UserDisabled(Exception):
    def __init__(self, user_id: uuid.UUID) -> None:
        self.user_id = user_id
        super().__init__(f"user {user_id} is disabled")
