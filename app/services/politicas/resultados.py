"""Resultados graduados y su combinación determinista.

Tipos (`{"tipo": …}` más sus datos):

- `allow`: no hace nada (útil con «detener»).
- `auto_approve`: se aprueba sin revisión humana… si nada más lo impide.
- `warn` {mensaje}: se envía marcado.
- `require_justification` {mensaje}: hay que explicar el porqué.
- `require_attachment` {tipos_de_documento: [...], mensaje}: hay que adjuntar.
- `add_approval_levels` {niveles: n} o {pasos: [paso, …]}: más aprobación.
  Un nivel es el siguiente responsable en la cadena de quien pide.
  Un paso: {nombre, approver_type (role|user|manager|manager_level|
  any_in_department|group), approver_role, approver_user_id,
  approver_department, approver_group_id, approver_level, required_approvals}.
- `notify` {destinatarios: [{tipo: persona|rol|responsable|grupo|departamento|
  solicitante, valor}], canales: [app|email|canal], mensaje}.
- `block` {mensaje}: no se puede enviar. SOLO si se configura explícitamente.
- `set_field` {campo, valor}: fija un campo asignable del dominio.
- `tag` {etiqueta}.
- `waitlist` {mensaje}: la petición queda en lista de espera (solo en los
  dominios que la admiten, `Dominio.admite_lista_de_espera`; tarea #25).
- Resultados propios de un dominio (`Dominio.resultados_propios`, p. ej. el
  `cupo` de ausencias): se validan con sus parámetros, el dominio los resuelve
  al evaluar (`resolver_propio`) y los que sigan sin resolver se devuelven en
  `propios`.

Combinación (la misma entrada da siempre la misma salida):

1. `block` manda: decisión `block`; los demás resultados se conservan en la
   explicación pero no se aplican.
2. Niveles de aprobación: el MÁXIMO de `niveles` de todas las reglas (no la
   suma: dos reglas que piden «+1» piden lo mismo); los `pasos` concretos se
   unen sin repetir aprobador, en orden de prioridad de la política y de la
   regla.
3. Requisitos (`require_*`), avisos y etiquetas: la unión.
4. `notify`: la unión de destinatarios y de canales, por mensaje.
5. `set_field` sobre el mismo campo: gana la política de mayor prioridad y,
   dentro de ella, la regla de menor orden.
6. `auto_approve` solo si no hay bloqueo, ni niveles añadidos, ni avisos, ni
   requisitos, ni lista de espera. Decisión final:
   block > waitlist > review > auto_approve > allow
   (`review` = hay que pasar por el flujo de aprobación; `waitlist` = espera
   plaza y, cuando la tenga, pasa por el flujo).
"""
from __future__ import annotations

from app.services.textos_de_salida import texto
TIPOS = ("allow", "auto_approve", "warn", "require_justification", "require_attachment",
         "add_approval_levels", "notify", "block", "set_field", "tag", "waitlist")
TIPOS_DE_APROBADOR = ("role", "user", "manager", "manager_level", "any_in_department", "group")
DESTINATARIOS = ("persona", "rol", "responsable", "grupo", "departamento", "solicitante")
CANALES = ("app", "email", "canal")
MAX_NIVELES = 10


def _error_de_resultado(errores: list, ruta: str, clave: str, **datos) -> None:
    errores.append({"ruta": ruta, "mensaje": texto(clave, **datos)})


def _validar_lista_de_espera(dominio, r: dict, donde: str, errores: list, tipos_de_documento: list) -> None:
    if not dominio.admite_lista_de_espera:
        _error_de_resultado(errores, donde, "pol.resultado.sin_lista_espera")


#: Tipo de aprobador → el dato que lo identifica (los que no están aquí no necesitan ninguno).
_DATO_DEL_APROBADOR = {"role": "approver_role", "user": "approver_user_id", "group": "approver_group_id",
                       "any_in_department": "approver_department", "manager_level": "approver_level"}


def _validar_pasos(pasos: list, donde: str, errores: list) -> None:
    for j, p in enumerate(pasos):
        if p.get("approver_type") not in TIPOS_DE_APROBADOR:
            _error_de_resultado(errores, f"{donde}.pasos[{j}]", "pol.resultado.elige_aprobador")
        clave = _DATO_DEL_APROBADOR.get(p.get("approver_type"))
        if clave and not p.get(clave):
            _error_de_resultado(errores, f"{donde}.pasos[{j}]", "pol.resultado.falta_aprobador")


def _validar_niveles(dominio, r: dict, donde: str, errores: list, tipos_de_documento: list) -> None:
    n, pasos = r.get("niveles"), r.get("pasos") or []
    if not n and not pasos:
        _error_de_resultado(errores, donde, "pol.resultado.niveles_o_pasos")
    if n and not (1 <= int(n) <= MAX_NIVELES):
        _error_de_resultado(errores, donde, "pol.resultado.niveles", n=MAX_NIVELES)
    _validar_pasos(pasos, donde, errores)


def _validar_aviso(dominio, r: dict, donde: str, errores: list, tipos_de_documento: list) -> None:
    if not r.get("destinatarios"):
        _error_de_resultado(errores, donde, "pol.resultado.elige_avisado")
    if any(d.get("tipo") not in DESTINATARIOS for d in r.get("destinatarios") or []):
        _error_de_resultado(errores, donde, "pol.resultado.destinatario")
    if not r.get("canales") or any(c not in CANALES for c in r.get("canales")):
        _error_de_resultado(errores, donde, "pol.resultado.canal_valido")


def _validar_adjunto(dominio, r: dict, donde: str, errores: list, tipos_de_documento: list) -> None:
    malos = [x for x in r.get("tipos_de_documento") or [] if x not in tipos_de_documento]
    if malos:
        _error_de_resultado(errores, donde, "pol.resultado.tipo_documento", tipos=malos)


def _validar_campo_fijado(dominio, r: dict, donde: str, errores: list, tipos_de_documento: list) -> None:
    campo = dominio.campo(r.get("campo") or "")
    if campo is None or not campo.asignable:
        _error_de_resultado(errores, donde, "pol.resultado.campo_no_fijable")


def _validar_etiqueta(dominio, r: dict, donde: str, errores: list, tipos_de_documento: list) -> None:
    if not (r.get("etiqueta") or "").strip():
        _error_de_resultado(errores, donde, "pol.resultado.etiqueta")


def _validar_bloqueo(dominio, r: dict, donde: str, errores: list, tipos_de_documento: list) -> None:
    if not (r.get("mensaje") or "").strip():
        _error_de_resultado(errores, donde, "pol.resultado.bloqueo_mensaje")


#: Tipo de resultado → su validación (los que no están aquí no tienen datos que validar).
_VALIDADORES = {"waitlist": _validar_lista_de_espera, "add_approval_levels": _validar_niveles,
                "notify": _validar_aviso, "require_attachment": _validar_adjunto, "set_field": _validar_campo_fijado,
                "tag": _validar_etiqueta, "block": _validar_bloqueo}


def validar(dominio, resultados: list, ruta: str, errores: list, tipos_de_documento: list[str]) -> None:
    for i, r in enumerate(resultados or []):
        donde = f"{ruta}[{i}]"
        t = (r or {}).get("tipo")
        propio = dominio.resultado_propio(t) if t not in TIPOS else None
        if propio is not None:
            _validar_propio(dominio, propio, r, donde, errores, tipos_de_documento)
            continue
        if t not in TIPOS:
            _error_de_resultado(errores, donde, "pol.resultado.desconocido", tipo=t)
            continue
        validador = _VALIDADORES.get(t)
        if validador is not None:
            validador(dominio, r, donde, errores, tipos_de_documento)


def _validar_destinatarios(destinatarios, donde: str, errores: list) -> None:
    if any((d or {}).get("tipo") not in DESTINATARIOS for d in destinatarios or []):
        errores.append({"ruta": donde, "mensaje": texto("pol.resultado.destinatario")})


def _validar_parametro(dominio, p, v, ruta: str, errores: list, tipos_de_documento: list) -> None:
    """Un parámetro con valor de un resultado propio, según su tipo."""
    if p.tipo == "numero":
        try:
            n = float(v)
        except (TypeError, ValueError):
            _error_de_resultado(errores, ruta, "pol.resultado.param_numero", campo=p.etiqueta)
            return
        if p.minimo is not None and n < p.minimo:
            _error_de_resultado(errores, ruta, "pol.resultado.param_minimo", campo=p.etiqueta, minimo=f"{p.minimo:g}")
    elif p.tipo == "enum" and p.opciones and v not in {o.valor for o in p.opciones}:
        _error_de_resultado(errores, ruta, "pol.resultado.param_valor", campo=p.etiqueta, valor=v)
    elif p.tipo == "resultados":
        anidados = [x for x in v if (x or {}).get("tipo") not in {q.clave for q in dominio.resultados_propios}]
        if len(anidados) != len(v):
            _error_de_resultado(errores, ruta, "pol.resultado.anidado")
        validar(dominio, anidados, ruta, errores, tipos_de_documento)
    elif p.tipo == "destinatarios":
        _validar_destinatarios(v, ruta, errores)
    elif p.tipo == "canales" and any(c not in CANALES for c in v):
        _error_de_resultado(errores, ruta, "pol.resultado.canal")


def _validar_propio(dominio, propio, r: dict, donde: str, errores: list, tipos_de_documento: list) -> None:
    """Los parámetros de un resultado propio, con su tipo (la pantalla los pinta igual)."""
    for p in propio.parametros:
        if p.visible_si and r.get(p.visible_si[0]) not in p.visible_si[1]:
            continue
        v = r.get(p.clave)
        ruta = f"{donde}.{p.clave}"
        vacio = v is None or v == "" or v == []
        if not vacio:
            _validar_parametro(dominio, p, v, ruta, errores, tipos_de_documento)
        elif p.obligatorio and p.tipo not in ("resultados", "destinatarios", "canales", "booleano"):
            _error_de_resultado(errores, ruta, "pol.resultado.falta_param", campo=p.etiqueta)


def _clave_de_paso(p: dict) -> tuple:
    return (p.get("approver_type"), p.get("approver_role"), p.get("approver_user_id"),
            p.get("approver_department"), p.get("approver_group_id"), p.get("approver_level"))


class _Combinacion:
    """Lo que se va juntando al combinar: la salida y lo ya visto (pasos, requisitos, autoaprobación)."""

    def __init__(self):
        self.salida = {"decision": "allow", "bloqueos": [], "avisos": [], "requisitos": [], "niveles": 0,
                       "pasos": [], "avisar": [], "campos": {}, "etiquetas": [], "auto_aprobar": False,
                       "origenes": {}, "lista_de_espera": [], "propios": []}
        self.vistos_pasos: set = set()
        self.vistas_req: set = set()
        self.auto = False

    def bloqueo(self, t: str, r: dict, o: dict) -> None:
        self.salida["bloqueos"].append({"mensaje": r.get("mensaje"), **o})

    def aviso(self, t: str, r: dict, o: dict) -> None:
        self.salida["avisos"].append({"mensaje": r.get("mensaje"), **o})

    def requisito(self, t: str, r: dict, o: dict) -> None:
        clave = (t, tuple(sorted(r.get("tipos_de_documento") or [])))
        if clave not in self.vistas_req:
            self.vistas_req.add(clave)
            self.salida["requisitos"].append({"tipo": t, "tipos_de_documento": list(clave[1]),
                                              "mensaje": r.get("mensaje"), **o})

    def niveles(self, t: str, r: dict, o: dict) -> None:
        """El máximo de niveles (no la suma) y la unión de pasos sin repetir aprobador."""
        if r.get("niveles") and int(r["niveles"]) > self.salida["niveles"]:
            self.salida["niveles"] = int(r["niveles"])
            self.salida["origenes"]["niveles"] = o
        for p in r.get("pasos") or []:
            if _clave_de_paso(p) not in self.vistos_pasos:
                self.vistos_pasos.add(_clave_de_paso(p))
                self.salida["pasos"].append({**p, "origen": o})

    def avisar(self, t: str, r: dict, o: dict) -> None:
        self.salida["avisar"].append({"destinatarios": r.get("destinatarios") or [],
                                      "canales": sorted(set(r.get("canales") or ["app"])),
                                      "mensaje": r.get("mensaje"), **o})

    def campo(self, t: str, r: dict, o: dict) -> None:
        # El primero que llega es el de mayor prioridad: gana.
        self.salida["campos"].setdefault(r.get("campo"), {"valor": r.get("valor"), **o})

    def etiqueta(self, t: str, r: dict, o: dict) -> None:
        e = (r.get("etiqueta") or "").strip()
        if e and e not in self.salida["etiquetas"]:
            self.salida["etiquetas"].append(e)

    def autoaprobar(self, t: str, r: dict, o: dict) -> None:
        self.auto = True

    def lista_de_espera(self, t: str, r: dict, o: dict) -> None:
        self.salida["lista_de_espera"].append({"mensaje": r.get("mensaje"), **o})

    def propio(self, t, r: dict, o: dict) -> None:
        # Resultado propio del dominio que el dominio no resolvió al evaluar.
        self.salida["propios"].append({**r, **o})

    def decidir(self) -> dict:
        """block > waitlist > review > auto_approve > allow."""
        s = self.salida
        if s["bloqueos"]:
            s["decision"] = "block"
        elif s["lista_de_espera"]:
            s["decision"] = "waitlist"
        elif s["niveles"] or s["pasos"] or s["avisos"] or s["requisitos"]:
            s["decision"] = "review"
        elif self.auto:
            s["decision"] = "auto_approve"
            s["auto_aprobar"] = True
        return s


#: Tipo de resultado → cómo se suma a la combinación (`allow` no suma nada).
_COMBINAR = {"block": _Combinacion.bloqueo, "warn": _Combinacion.aviso,
             "require_justification": _Combinacion.requisito, "require_attachment": _Combinacion.requisito,
             "add_approval_levels": _Combinacion.niveles, "notify": _Combinacion.avisar,
             "set_field": _Combinacion.campo, "tag": _Combinacion.etiqueta, "auto_approve": _Combinacion.autoaprobar,
             "waitlist": _Combinacion.lista_de_espera}


def combinar(aplicados: list[tuple[dict, dict]]) -> dict:
    """`aplicados`: [(origen, resultado)], ya en orden de prioridad (política
    de mayor prioridad primero, reglas por orden). `origen` = {politica_id,
    politica, regla_id, regla}. Devuelve el resultado combinado."""
    c = _Combinacion()
    for origen, r in aplicados:
        t = r.get("tipo")
        o = {k: origen.get(k) for k in ("politica_id", "politica", "regla_id", "regla")}
        accion = _COMBINAR.get(t) if t in TIPOS else _Combinacion.propio
        if accion is not None:
            accion(c, t, r, o)
    return c.decidir()
