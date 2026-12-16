from sqlalchemy.orm import DeclarativeBase

from app.db.referencias_vacias import registrar as _registrar_referencias_vacias


class Base(DeclarativeBase):
    pass


_registrar_referencias_vacias(Base)
