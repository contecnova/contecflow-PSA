"""La paleta de marca de los documentos generados: un solo sitio.

Auditoría 2026-08 (hallazgo 18 y hallazgo nuevo). Los seis colores de marca
estaban escritos en duro **91 veces repartidas por 29 ficheros**, y cada
generador de PDF los redefinía como variables locales. Un cambio de marca
obligaba a tocarlos todos y a acertar en los 29.

Este módulo es la fuente de verdad para la capa de documentos. No pretende ser
la única del producto —el frontend tiene su propio sistema de tokens CSS— pero
sí la única del lado servidor.

## La marca del cliente

`OrgBranding` (`app/models/white_label.py`) define cinco colores y un nombre por
organización. **Ya llegan a los documentos**: `marca_de_organizacion()` los
resuelve y los generadores los aceptan. La decisión de producto fue que el
documento lleva la marca del tenant, no la de la plataforma.

Lo que no se sustituye, y por qué, está en la nota de `marca_de_organizacion`:
mapear los cinco colores uno a uno rompe el documento.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

from reportlab.lib import colors
from app.core.constantes import NOMBRE_DEL_PRODUCTO
from dataclasses import replace

_logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PaletaDeDocumento:
    """Los colores que usa un documento generado.

    Se guardan como cadenas hexadecimales y no como objetos de ReportLab para
    que la paleta se pueda leer de la base o de la configuración sin acoplarla a
    la librería de PDF. `color()` hace la conversión.
    """

    acento: str
    exito: str
    texto_principal: str
    texto_secundario: str
    fondo_de_cabecera: str
    fila_alterna: str
    fila_de_total: str
    linea_separadora: str
    borde_de_tabla: str
    #: El texto que va ENCIMA de `fondo_de_cabecera`. Antes iba fijo en
    #: `colors.white` dentro de cada generador, lo que hacia imposible que una
    #: marca clara tuviera cabecera legible. Ver `_texto_legible_sobre`.
    texto_sobre_cabecera: str
    #: PENDIENTE 96: los bytes del logotipo subido de la empresa (PNG, JPEG o WebP), o None. Va con la paleta porque
    #: la paleta es lo que TODOS los generadores ya reciben de `marca_de_organizacion`: así llega a cada cabecera sin
    #: cambiar ninguna firma. Lo dibuja `logotipo_de_cabecera`.
    logotipo: bytes | None = None

    def color(self, nombre: str):
        """El color de ReportLab para uno de los campos de la paleta."""
        return colors.HexColor(getattr(self, nombre))


# La paleta de Contecflow. Los valores son los que ya estaban en los
# generadores; no se ha cambiado ninguno.
#
# `fila_alterna` y `fila_de_total` diferían entre el generador de informes y el
# de facturas —`#f8fafc` frente a `#f0f9ff`— y esa diferencia se conserva
# pasándolas por parámetro: la factura tiene su propio matiz azulado a
# propósito, y unificarlo cambiaría el aspecto de un documento que se manda al
# cliente.
PALETA_POR_DEFECTO = PaletaDeDocumento(
    acento="#00d4ff",
    exito="#00e5a0",
    texto_principal="#1a1a2e",
    texto_secundario="#6b7280",
    fondo_de_cabecera="#0f172a",
    fila_alterna="#f8fafc",
    fila_de_total="#e0faf5",
    linea_separadora="#e2e8f0",
    borde_de_tabla="#cbd5e1",
    texto_sobre_cabecera="#ffffff",
)

# La variante de facturación: mismo azul de marca, filas con matiz azulado.
PALETA_DE_FACTURA = PaletaDeDocumento(
    **{
        **{c: getattr(PALETA_POR_DEFECTO, c) for c in PALETA_POR_DEFECTO.__slots__},
        "fila_alterna": "#f0f9ff",
        "borde_de_tabla": "#dee6ef",
    }
)

# La variante de los informes programados (`report_pdf_service`). Barrido 2026-11:
# antes eran constantes sueltas de ese fichero. Sus grises y su azul difieren de
# la paleta base (`#1e293b`/`#64748b`/`#4f8ef7` frente a `#1a1a2e`/`#6b7280`/
# `#00d4ff`) y se conservan: unificarlos cambiaria un documento que recibe el
# cliente. El acento y la cabecera los sustituye la marca de la empresa.
PALETA_DE_INFORME = PaletaDeDocumento(
    **{
        **{c: getattr(PALETA_POR_DEFECTO, c) for c in PALETA_POR_DEFECTO.__slots__},
        "acento": "#4f8ef7",
        "texto_principal": "#1e293b",
        "texto_secundario": "#64748b",
    }
)

# Colores de ESTADO de los documentos (no son marca: un aviso pintado con el color
# de marca deja de leerse como aviso). Verde, ambar y rojo.
COLOR_DE_EXITO = "#22c55e"
COLOR_DE_AVISO = "#f59e0b"
COLOR_DE_PELIGRO = "#ef4444"

#: El papel: fondo de las filas pares de una tabla.
COLOR_DE_PAPEL = "#ffffff"

# Tintes del certificado de firma (`signature_pdf`): gris de cuerpo, sombreado de
# fila y fondo del sello. Valores de antes, sin cambiar. El fondo de la evidencia
# es `fila_alterna` de la paleta base (el mismo `#f8fafc`).
TINTES_DE_FIRMA = {
    "gris_de_cuerpo": "#374151",
    "sombreado_de_fila": "#f9fafb",
    "fondo_del_sello": "#f0fdf9",
}


# ── La marca del cliente en sus documentos ───────────────────────────────────
#
# Auditoria 2026-08 (hallazgo 32). `OrgBranding` define cinco colores por
# organizacion y tiene pantalla, y ninguno llegaba a los documentos: el cliente
# configuraba su marca, la veia en la web, y sus facturas salian con los colores
# de Contecflow. Decision de producto tomada: **la factura lleva la marca del
# tenant**, no la de la plataforma.
#
# ## Por que NO se mapean los cinco colores
#
# Mapear los cinco uno a uno rompe el documento, y de dos formas concretas:
#
#   · `text_color` vale `#f8fafc` por defecto —texto CLARO, porque en la web va
#     sobre el fondo oscuro de la aplicacion—. Puesto en `texto_principal`
#     produce **texto blanco sobre papel blanco**: una factura ilegible que se
#     genera sin error;
#   · `secondary_color` es un tono saturado. Puesto en `fila_alterna` o
#     `fila_de_total`, que son tintes muy claros detras del texto de la tabla,
#     deja los importes ilegibles.
#
# Asi que se sustituye **solo lo que tiene significado inequivoco en un
# documento** —la banda de cabecera de la tabla, el acento y el texto sobre esa
# banda— y los tintes se quedan neutros. Un tinte neutro funciona debajo de
# cualquier tono de marca; uno saturado no funciona debajo de nada.
#
# ## Legibilidad: por que basta con elegir el texto y NO hay que tocar el fondo
#
# Nadie valida en la pantalla de marca que el texto se lea sobre el fondo, asi
# que hay que garantizarlo aqui. La pregunta es si basta con elegir el color del
# texto o hay que ajustar tambien el color de marca, y tiene respuesta cerrada.
#
# El contraste WCAG depende SOLO de la luminancia relativa, no del tono. Con
# blanco y negro puros como candidatos, el peor caso esta donde los dos empatan:
#
#     1,05 / (L + 0,05) = (L + 0,05) / 0,05
#     (L + 0,05)^2 = 0,0525   ->   L = 0,1791
#     contraste = 1,05 / 0,2291 = **4,58**
#
# Es decir: **para cualquier fondo, blanco o negro dan al menos 4,58**, por
# encima del 4,5 de WCAG AA. No hay ningun color de marca para el que haga falta
# oscurecer el fondo, y hay un test que lo recorre entero para comprobarlo.
#
# El detalle que si importa: los candidatos tienen que ser blanco y negro
# PUROS. Con un "casi negro" tipo `#111111` el minimo baja a 4,35 y aparece una
# banda de tonos medios sin solucion. Escrito aqui porque un cambio que parece
# cosmetico —suavizar el negro— rompe la garantia.


def _hex_valido(valor: str | None) -> str | None:
    """El color como `#rrggbb`, o `None` si no se puede interpretar.

    El campo es `String(20)` y lo rellena una persona por pantalla, asi que
    puede llegar `#fff`, `rgb(1,2,3)`, `azul` o vacio. Nada de eso puede tumbar
    la generacion de una factura: lo que no se entiende se ignora y se usa el
    color por defecto.
    """
    if not isinstance(valor, str):
        return None
    v = valor.strip().lstrip("#")
    _HEX = "0123456789abcdefABCDEF"
    if len(v) == 3 and all(c in _HEX for c in v):
        v = "".join(c * 2 for c in v)          # #fff -> #ffffff
    if len(v) != 6 or not all(c in _HEX for c in v):
        return None
    return "#" + v.lower()


def _luminancia(hexa: str) -> float:
    """Luminancia relativa WCAG de un `#rrggbb`."""
    def lineal(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (lineal(int(hexa[i:i + 2], 16) / 255) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contraste(uno: str, otro: str) -> float:
    """La razón de contraste WCAG entre dos colores. 1 es nada, 21 el máximo."""
    a, b = _luminancia(uno), _luminancia(otro)
    claro, oscuro = max(a, b), min(a, b)
    return (claro + 0.05) / (oscuro + 0.05)


#: El mínimo de WCAG AA para texto normal. Por debajo hay gente que no lo lee, y
#: una factura la lee cualquiera.
CONTRASTE_MINIMO = 4.5

#: Los dos candidatos de texto. PUROS, no «casi»: ver la nota de la cabecera —
#: con `#111111` el mínimo garantizado baja de 4,58 a 4,35 y deja de cumplirse.
_BLANCO = "#ffffff"
_NEGRO = "#000000"


def _texto_legible_sobre(fondo: str, preferido: str | None) -> str:
    """El color de texto que de verdad se lee sobre `fondo`.

    Se respeta `preferido` cuando cumple el mínimo —el cliente eligió ese color
    y hay que honrarlo si funciona— y si no, blanco o negro, el que más
    contraste dé. Nunca devuelve algo por debajo de 4,5: la nota de la cabecera
    demuestra que siempre hay una opción con 4,58 o más.

    No se avisa por log a propósito: esto se evalúa en cada documento generado y
    llenaría el registro. Quien configura la marca lo ve en el resultado.
    """
    if preferido and _contraste(preferido, fondo) >= CONTRASTE_MINIMO:
        return preferido
    return max((_BLANCO, _NEGRO), key=lambda c: _contraste(c, fondo))


@dataclass(frozen=True, slots=True)
class MarcaDeDocumento:
    """Lo que un generador necesita saber de la marca del cliente.

    Colores y nombre juntos porque salen de la misma fila: resolverlos por
    separado serían dos consultas por documento.
    """

    paleta: PaletaDeDocumento
    nombre: str


def marca_de_organizacion(db, organization_id, *, base=None,
                          nombre_por_defecto: str = "", con_logotipo: bool = True) -> MarcaDeDocumento:
    """La marca con la que hay que dibujar un documento de esa organización.

    Sustituye **sólo** los tres colores con significado inequívoco en un
    documento y deja neutros los tintes de tabla — la nota de arriba explica por
    qué mapear los cinco rompe el documento.

    Degrada en todos los escenarios en que puede faltar información, porque
    emitir la factura importa más que emitirla con la marca correcta:

      · sin `organization_id` (trabajos de fondo, superadministrador) → base;
      · sin fila de `OrgBranding` (organización que nunca la configuró) → base;
      · con la consulta fallando → base, avisando por log;
      · con un color ilegible o mal escrito → el campo por defecto de base,
        **campo a campo**: un `accent_color` mal escrito no tira el
        `primary_color` que sí estaba bien.

    **El logotipo** (PENDIENTE 96) es el SUBIDO en Ajustes › Marca (`logo_clave`): se lee del almacén de la
    empresa con la caché común (`logotipo_de_empresa.bytes_del_logotipo`) y va en `paleta.logotipo`. El enlace
    externo `logo_url` sigue sin traerse, y es deliberado: descargarlo al generar el PDF sería una petición saliente
    a un destino que controla el cliente —SSRF— y metería su latencia y sus caídas en la ruta de emitir una factura.
    Sin logotipo subido, o si no se puede leer, el documento sale como antes. `con_logotipo=False` para quien solo
    quiere el nombre (`textos_de_salida.nombre_de_marca`): no lee la imagen.
    """

    if base is None:
        base = PALETA_POR_DEFECTO
    marca_vacia = MarcaDeDocumento(paleta=base, nombre=nombre_por_defecto)

    if not organization_id:
        return marca_vacia

    try:
        from app.models.white_label import OrgBranding
        fila = (db.query(OrgBranding)
                  .filter(OrgBranding.organization_id == organization_id)
                  .first())
    except Exception:
        # Un fallo al leer la marca no puede impedir emitir una factura.
        _logger.warning(
            "no se pudo leer la marca de la organizacion %s; se usa la paleta "
            "por defecto", organization_id, exc_info=True,
        )
        return marca_vacia

    if fila is None:
        return marca_vacia

    cabecera = _hex_valido(fila.primary_color) or base.fondo_de_cabecera
    nombre = (fila.app_name or "").strip() or nombre_por_defecto
    return MarcaDeDocumento(
        paleta=replace(
            base,
            logotipo=_logotipo_de(organization_id, getattr(fila, "logo_clave", None)) if con_logotipo else None,
            fondo_de_cabecera=cabecera,
            acento=_hex_valido(fila.accent_color) or base.acento,
            texto_sobre_cabecera=_texto_legible_sobre(
                cabecera, _hex_valido(fila.text_color)
            ),
        ),
        nombre=nombre,
    )


def _logotipo_de(organization_id, clave) -> bytes | None:
    """Los bytes del logotipo subido, o None (sin logotipo o ilegible: el documento sale igual, sin él)."""
    if not clave:
        return None
    try:
        from app.services.logotipo_de_empresa import bytes_del_logotipo
        datos = bytes_del_logotipo(str(organization_id), clave)
    except Exception:  # emitir el documento importa más que llevar el logotipo
        _logger.warning("no se pudo leer el logotipo de la organizacion %s", organization_id, exc_info=True)
        return None
    return datos[0] if datos else None


# ── El logotipo en la cabecera de los documentos (PENDIENTE 96) ──────────────
#
# Medidas del dibujo (como los `cm` de cada generador, son maquetación, no un
# límite de negocio): alto máximo y ancho máximo del logotipo. Se escala sin
# deformar hasta caber en los dos.
ALTO_MAXIMO_DEL_LOGOTIPO_CM = 1.6
ANCHO_MAXIMO_DEL_LOGOTIPO_CM = 6.0


def logotipo_de_cabecera(paleta) -> list:
    """`[imagen, espacio]` con el logotipo de la empresa para poner al principio de la cabecera, o `[]`.

    Un solo sitio para todos los PDF: la factura (`invoice_pdf`), los informes tabulares y programados
    (`report_pdf_service`) y los que usan `marco_de_marca` (cuaderno, demanda, portal). Nunca rompe el documento:
    una imagen que ReportLab no sabe leer se omite.
    """
    datos = getattr(paleta, "logotipo", None)
    if not datos:
        return []
    try:
        import io
        from reportlab.lib.units import cm
        from reportlab.lib.utils import ImageReader
        from reportlab.platypus import Image, Spacer
        ancho, alto = ImageReader(io.BytesIO(datos)).getSize()
        escala = min(ALTO_MAXIMO_DEL_LOGOTIPO_CM * cm / alto, ANCHO_MAXIMO_DEL_LOGOTIPO_CM * cm / ancho)
        imagen = Image(io.BytesIO(datos), width=ancho * escala, height=alto * escala)
        imagen.hAlign = "LEFT"
        return [imagen, Spacer(1, 6)]
    except Exception:
        _logger.warning("el logotipo de la empresa no se pudo dibujar en el PDF; se omite", exc_info=True)
        return []


# ── Cabecera y pie de marca para los documentos sueltos (D-22, 30-11-2026) ────

def marco_de_marca(marca: "MarcaDeDocumento", idioma: str | None = None, fuente: str = "Helvetica",
                   fuente_negrita: str = "Helvetica-Bold") -> tuple[list, list]:
    """(cabecera, pie) con la marca de la empresa, como flowables de ReportLab.

    La cabecera es el nombre de la empresa en su color de acento y una línea; el pie, la línea
    separadora y el texto `pdf.pie_informe` (el mismo de los informes). Lo usan los PDF que
    montan su propio `SimpleDocTemplate` (cuaderno, resumen ejecutivo de demanda) para llevar la
    misma marca que el resto. PENDIENTE 96: con el logotipo subido de la empresa delante, si lo hay.
    """
    # import tardío: reportlab.lib.styles no se carga al arrancar
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.textos_de_salida import texto
    from reportlab.lib.styles import ParagraphStyle  # import tardío: ídem
    # import tardío: reportlab.platypus no se carga al arrancar
    from reportlab.platypus import HRFlowable, Paragraph, Spacer
    # import tardío: los tests sustituyen `today`
    from app.core.timeutil import today

    paleta = marca.paleta
    nombre = marca.nombre or NOMBRE_DEL_PRODUCTO
    est_nombre = ParagraphStyle("marca_nombre", fontName=fuente_negrita, fontSize=10, leading=13,
                                textColor=paleta.color("acento"))
    est_pie = ParagraphStyle("marca_pie", fontName=fuente, fontSize=8, leading=10,
                             textColor=paleta.color("texto_secundario"))
    cabecera = logotipo_de_cabecera(paleta) + [
        Paragraph(nombre, est_nombre),
        HRFlowable(width="100%", thickness=1, color=paleta.color("acento"), spaceAfter=8)]
    pie = [Spacer(1, 16),
           HRFlowable(width="100%", thickness=0.5, color=paleta.color("linea_separadora")),
           Paragraph(texto("pdf.pie_informe", idioma, marca=nombre, anio=str(today().year)), est_pie)]
    return cabecera, pie
