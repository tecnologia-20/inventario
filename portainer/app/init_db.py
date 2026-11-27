"""`python -m app.init_db` — crea esquema, semillas y administrador inicial."""
from __future__ import annotations

from .db import init_db


def main() -> None:
    init_db()
    print("parsun.db lista: esquema, 25 estados y usuario 'admin' (contraseña admin12345)")


if __name__ == "__main__":
    main()
