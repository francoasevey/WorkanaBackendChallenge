"""Usuario de sistema para uso directo/dev (sin gateway autenticado). Las FKs de
documents/conversations exigen un user_id; este helper lo asegura. En el flujo real el
user_id viene del JWT y este fallback no se usa.
"""
from uuid import UUID

from app.db.models.user import User
from app.repositories.user_repository import UserRepository

SYSTEM_EMAIL = "system@ai-service.local"


async def ensure_system_user_id(users: UserRepository) -> UUID:
    user = await users.get_by_email(SYSTEM_EMAIL)
    if user is None:
        user = await users.add(User(email=SYSTEM_EMAIL, password_hash="!unusable"))
    return user.id
