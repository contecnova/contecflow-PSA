"""Contexto común de la siembra «historia» (10 años de uso de la demo).

Lo comparten todos los módulos de `app/db/seed_parts/historia/` (contrato en LEEME.md):
azar con semilla fija (demo reproducible), fechas, nombres ficticios, registro de ids
compartidos e inserción masiva por lotes que respeta la empresa (RLS / vigilante de
escritura masiva de `app/db/session.py`).

Datos 100 % ficticios: nombres y empresas generados combinando listas; ningún dato real
de personas. Solo se ejecuta fuera de producción (`exigir_entorno_no_productivo`).
"""
from __future__ import annotations

import random
import unicodedata
import uuid
from contextlib import nullcontext
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Iterable, Sequence

from sqlalchemy import insert, select, String

#: Semilla fija: dos siembras el mismo día producen los mismos datos.
SEMILLA = 20161213
#: Años de historia.
ANIOS = 10
#: Filas por sentencia en `insertar_masivo`.
LOTE = 1000

NOMBRES = (
    "Ana", "Luis", "Marta", "Carlos", "Sara", "Diego", "Elena", "Javier", "Lucía", "Pablo", "Laura", "Sergio",
    "Paula", "Andrés", "Carmen", "Raúl", "Irene", "Álvaro", "Nuria", "Hugo", "Cristina", "Iván", "Beatriz",
    "Rubén", "Silvia", "Adrián", "Patricia", "Óscar", "Alba", "Mario", "Noelia", "Víctor", "Rocío", "Daniel",
    "Inés", "Gonzalo", "Clara", "Jorge", "Eva", "Fernando", "Lorena", "Manuel", "Teresa", "Alberto", "Sonia",
    "Miguel", "Julia", "Ricardo", "Marina", "Tomás", "Celia", "Rafael", "Olga", "Enrique", "Natalia", "Samuel",
    "Aitana", "Bruno", "Claudia", "Emilio", "Gema", "Héctor", "Lidia", "Marcos", "Pilar", "Quique", "Rosa",
    "Emma", "Oliver", "Sophie", "James", "Grace", "Thomas", "Chloe", "William", "Hannah", "George", "Lily",
)
APELLIDOS = (
    "García", "Fernández", "González", "Rodríguez", "López", "Martínez", "Sánchez", "Pérez", "Gómez", "Martín",
    "Jiménez", "Ruiz", "Hernández", "Díaz", "Moreno", "Muñoz", "Álvarez", "Romero", "Alonso", "Gutiérrez",
    "Navarro", "Torres", "Domínguez", "Vázquez", "Ramos", "Gil", "Ramírez", "Serrano", "Blanco", "Molina",
    "Morales", "Suárez", "Ortega", "Delgado", "Castro", "Ortiz", "Rubio", "Marín", "Sanz", "Iglesias", "Núñez",
    "Medina", "Garrido", "Cortés", "Castillo", "Santos", "Lozano", "Guerrero", "Cano", "Prieto", "Méndez",
    "Cruz", "Calvo", "Gallego", "Vidal", "León", "Herrera", "Márquez", "Peña", "Flores", "Cabrera", "Campos",
    "Vega", "Fuentes", "Carrasco", "Diez", "Reyes", "Caballero", "Nieto", "Aguilar", "Pascual", "Santana",
    "Smith", "Taylor", "Brown", "Wilson", "Evans", "Walker", "Wright", "Green", "Hall", "Clarke", "Baker",
)
_RAIZ_EMPRESA = (
    "Iber", "Nova", "Atlántica", "Meseta", "Levante", "Cantábrica", "Norte", "Sur", "Central", "Delta", "Alfa",
    "Omega", "Vértice", "Horizonte", "Faro", "Puerto", "Sierra", "Valle", "Río", "Cumbre", "Prisma", "Nexo",
    "Aurora", "Brisa", "Cénit", "Ébano", "Granito", "Lince", "Olivo", "Roble", "Sol", "Tajo", "Duero", "Ebro",
    "Bright", "North", "Blue", "Green", "Silver", "Oak", "River", "Summit", "Harbor", "Pioneer",
)
_SECTOR_EMPRESA = (
    "Logística", "Energía", "Seguros", "Alimentación", "Ingeniería", "Construcciones", "Farma", "Retail",
    "Telecom", "Banca", "Salud", "Turismo", "Automoción", "Textil", "Consultores", "Sistemas", "Software",
    "Transportes", "Agro", "Medios", "Educación", "Inmobiliaria", "Química", "Metal",
    "Logistics", "Energy", "Health", "Systems", "Retail", "Media",
)
_FORMA_EMPRESA = ("S.L.", "S.A.", "S.L.U.", "S. Coop.", "Group", "Ltd.", "Holding S.A.", "y Asociados S.L.")


def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def hoy_menos_anios(hoy: date, anios: int) -> date:
    try:
        return hoy.replace(year=hoy.year - anios)
    except ValueError:   # 29 de febrero
        return hoy.replace(year=hoy.year - anios, day=28)


class Contexto:
    """Estado compartido de una siembra de historia. Ver LEEME.md."""

    def __init__(self, db, hoy: date | None = None, semilla: int = SEMILLA):
        self.db = db
        self.rng = random.Random(semilla)
        self.hoy: date = hoy or date.today()
        self.inicio: date = hoy_menos_anios(self.hoy, ANIOS)
        self.org_id: str | None = None
        self.orgs: list[str] = []
        self._registro: dict[str, list] = {}
        self._contadores: dict[str, int] = {}
        self._cargar_base(db)

    # ── Base ya sembrada por `app.db.seed` ────────────────────────────────────
    def _cargar_base(self, db) -> None:
        from app.db.seed_parts._sesion import SLUG_DEMO
        from app.models.mfa import Organization

        orgs = db.execute(select(Organization.id, Organization.slug).order_by(Organization.slug)).all()
        self.orgs = [o.id for o in orgs]
        demo = next((o.id for o in orgs if o.slug == SLUG_DEMO), None)
        self.org_id = demo or (self.orgs[0] if self.orgs else None)
        if self.org_id:
            db.info["organization_id"] = self.org_id
        precarga = {
            "usuarios": ("app.models.user", "User"),
            "clientes": ("app.models.clients", "Client"),
            "proyectos": ("app.models.project", "Project"),
            "departamentos": ("app.models.settings", "Department"),
        }
        import importlib
        for clave, (modulo, clase) in precarga.items():
            modelo = getattr(importlib.import_module(modulo), clase)
            consulta = select(modelo.id)
            if "organization_id" in modelo.__table__.c and self.org_id:
                consulta = consulta.where(modelo.__table__.c.organization_id == self.org_id)
            self._registro[clave] = [fila[0] for fila in db.execute(consulta).all()]

    # ── Registro de ids compartidos entre módulos ─────────────────────────────
    def registrar(self, clave: str, ids: Iterable, reemplazar: bool = False) -> list:
        lista = list(ids)
        if reemplazar or clave not in self._registro:
            self._registro[clave] = lista
        else:
            self._registro[clave].extend(lista)
        return self._registro[clave]

    def obtener(self, clave: str) -> list:
        """Los ids registrados con `clave` (lista vacía si nadie los registró)."""
        return list(self._registro.get(clave, ()))

    def claves(self) -> list[str]:
        return sorted(self._registro)

    # ── Azar y fechas ─────────────────────────────────────────────────────────
    def elegir(self, opciones: Sequence, k: int | None = None, pesos: Sequence[float] | None = None):
        """Un elemento (k=None) o k elementos distintos (k <= len) de `opciones`."""
        if not opciones:
            return None if k is None else []
        if k is None:
            return self.rng.choices(opciones, weights=pesos)[0] if pesos else self.rng.choice(opciones)
        return self.rng.sample(list(opciones), min(k, len(opciones)))

    def fecha(self, desde: date | None = None, hasta: date | None = None) -> date:
        desde, hasta = desde or self.inicio, hasta or self.hoy
        dias = max((hasta - desde).days, 0)
        return desde + timedelta(days=self.rng.randint(0, dias))

    def instante(self, desde: date | None = None, hasta: date | None = None) -> datetime:
        """Un instante con zona (UTC) en horario laboral entre `desde` y `hasta`."""
        d = self.fecha(desde, hasta)
        return datetime.combine(d, time(self.rng.randint(7, 19), self.rng.randint(0, 59), self.rng.randint(0, 59)),
                                tzinfo=timezone.utc)

    @staticmethod
    def fechas_laborables(desde: date, hasta: date) -> list[date]:
        """Días de lunes a viernes entre `desde` y `hasta` (ambos incluidos). Los festivos los
        descuenta quien los necesite (tabla `holidays`)."""
        dias, d = [], desde
        while d <= hasta:
            if d.weekday() < 5:
                dias.append(d)
            d += timedelta(days=1)
        return dias

    def importe(self, minimo: float = 50, maximo: float = 50_000, decimales: int = 2) -> float:
        return round(self.rng.uniform(minimo, maximo), decimales)

    # ── Nombres ficticios ─────────────────────────────────────────────────────
    def nombre_persona(self) -> str:
        return f"{self.rng.choice(NOMBRES)} {self.rng.choice(APELLIDOS)} {self.rng.choice(APELLIDOS)}"

    def nombre_empresa(self) -> str:
        return f"{self.rng.choice(_RAIZ_EMPRESA)} {self.rng.choice(_SECTOR_EMPRESA)} {self.rng.choice(_FORMA_EMPRESA)}"

    @staticmethod
    def usuario_de(nombre: str) -> str:
        """«Ana García López» → «ana.garcia» (sin tildes)."""
        partes = _sin_tildes(nombre).lower().split()
        return ".".join(partes[:2]) if len(partes) > 1 else partes[0]

    def email_de(self, nombre: str, dominio: str = "example.com") -> str:
        return f"{self.usuario_de(nombre)}.{self.siguiente('email')}@{dominio}"

    def siguiente(self, serie: str) -> int:
        """Contador correlativo por serie (para códigos legibles únicos: PRJ-0001…)."""
        self._contadores[serie] = self._contadores.get(serie, 0) + 1
        return self._contadores[serie]

    def codigo(self, prefijo: str, ancho: int = 5) -> str:
        return f"{prefijo}-H{self.siguiente('codigo:' + prefijo):0{ancho}d}"

    # ── Inserción masiva ──────────────────────────────────────────────────────
    def insertar_masivo(self, db, modelo, filas: list[dict[str, Any]], lote: int = LOTE) -> list:
        """Inserta `filas` (dicts columna→valor) con INSERT core por lotes. Devuelve los ids.

        - Si la tabla tiene `organization_id`/`org_id` y la fila no lo trae, va la empresa
          demo (`self.org_id`). Las filas de otra empresa se escriben con `con_empresa`
          (el vigilante de escritura masiva exige que cada fila sea de la empresa de la sesión).
        - Si la clave primaria es texto (uuid) y no viene, se genera aquí para poder
          devolver los ids sin `RETURNING`.
        - Los `default=` de Python de las columnas los aplica el propio INSERT core.
        No hace commit: lo hace `sembrar_historia` al acabar cada módulo.
        """
        if not filas:
            return []
        from app.db.contexto_de_tenant import con_empresa

        tabla = modelo.__table__ if hasattr(modelo, "__table__") else modelo
        col_org = "organization_id" if "organization_id" in tabla.c else ("org_id" if "org_id" in tabla.c else None)
        pk = list(tabla.primary_key.columns)
        pk_texto = len(pk) == 1 and isinstance(pk[0].type, String)
        ids: list = [None] * len(filas)
        grupos: dict[Any, list[tuple[int, dict]]] = {}
        for n, fila in enumerate(filas):
            fila = dict(fila)
            if col_org and fila.get(col_org) is None and self.org_id:
                fila[col_org] = self.org_id
            if pk_texto and fila.get(pk[0].key) is None:
                fila[pk[0].key] = str(uuid.uuid4())
            # executemany exige las mismas claves en todas las filas del lote: se agrupa por
            # empresa y por juego de claves (rellenar con None pisaría los `default=`).
            grupos.setdefault((fila.get(col_org) if col_org else None, frozenset(fila)), []).append((n, fila))
        for (org, _claves), grupo in grupos.items():
            gestor = con_empresa(db, org) if (col_org and org) else nullcontext()
            with gestor:
                for i in range(0, len(grupo), lote):
                    trozo = grupo[i:i + lote]
                    valores = [f for _, f in trozo]
                    if pk_texto:
                        db.execute(insert(tabla), valores)
                        nuevos = [f[pk[0].key] for f in valores]
                    elif len(pk) == 1 and pk[0].key not in valores[0]:
                        nuevos = [r[0] for r in db.execute(insert(tabla).returning(pk[0], sort_by_parameter_order=True), valores).all()]
                    else:
                        db.execute(insert(tabla), valores)
                        nuevos = [f.get(pk[0].key) if len(pk) == 1 else tuple(f.get(c.key) for c in pk)
                                  for f in valores]
                    for (n, _), id_ in zip(trozo, nuevos, strict=True):
                        ids[n] = id_
        return ids
