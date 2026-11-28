"""Hash y verificación de contraseñas."""

from __future__ import annotations

import bcrypt


def hash_password(password: str) -> str:
    """Genera un hash bcrypt de la contraseña indicada."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed_password: str) -> bool:
    """Comprueba una contraseña contra su hash bcrypt."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed_password.encode("utf-8"))
    except ValueError:
        return False
