#!/usr/bin/env python3
"""
traza.py — Prueba de escritorio del compilador y la máquina virtual de BabyDuck.

Compila y ejecuta un programa mostrando todo lo que pasa por dentro:

  FASE 1  Compilación (evento por evento, con la línea aproximada del fuente)
          · altas en el directorio de funciones y en cada tabla de variables
          · cambios de scope, temporales (Avail), constantes nuevas
          · cada cuádruplo generado (con nombres y con direcciones)
          · PSaltos y rellenos de saltos; con --pilas también POper/PilaO/PTipos
          · al cerrar cada función: su tabla de variables y su tamaño (ERA)
  RESUMEN Directorio de funciones, todas las tablas, constantes y cuádruplos
  FASE 2  Ejecución, cuádruplo por cuádruplo
          · valores leídos y escritos (dirección + nombre)
          · creación (ERA), activación (GOSUB) y destrucción (RETURN/ENDFUNC)
            de registros de activación, con su contenido
          · pila de ejecución y salida del programa

No modifica el compilador: envuelve sus clases desde fuera.

Uso:
  python traza.py programa.bdduck
  python traza.py programa.bdduck --pilas              # también POper/PilaO/PTipos
  python traza.py programa.bdduck --entradas 5 2.5     # valores para read(), sin teclear
  python traza.py programa.bdduck --obj programa.json  # además guarda el código objeto
  python traza.py programa.bdduck --fase compilacion   # solo compilación
  python traza.py programa.bdduck > traza.txt          # a archivo (sin colores)
"""

import argparse
import builtins
import contextlib
import io
import json
import sys
from types import SimpleNamespace

import compilador.parser as P
import compilador.quadruples as Q
import compilador.semantics as S
import virt_machine as MV
import compilador.virt_memory as VMm
from obj import construir_obj

GLOBAL = S.GLOBAL_SCOPE
SEGMENTO_DE_BASE = {base: clave for clave, base in VMm.BASES.items()}

# ═══════════════════════════════════════════════════════════════════════
#  Presentación
# ═══════════════════════════════════════════════════════════════════════

COLOR = True


def c(codigo, texto):
    return f"\033[{codigo}m{texto}\033[0m" if COLOR else str(texto)


def negrita(t): return c("1", t)
def tenue(t): return c("2", t)
def rojo(t): return c("1;31", t)
def verde(t): return c("32", t)
def amarillo(t): return c("33", t)
def azul(t): return c("34", t)
def magenta(t): return c("35", t)
def cian(t): return c("36", t)


def banner(texto):
    linea = "═" * 78
    print("\n" + negrita(linea))
    print(negrita(f"  {texto}"))
    print(negrita(linea))


def subtitulo(texto):
    print("\n" + negrita(f"── {texto} ") + "─" * max(0, 74 - len(texto)))


def celda(x):
    return "_" if x is None else str(x)


def tabla(headers, filas, indent="  "):
    """Tabla con bordes. Una fila None dibuja un separador."""
    filas = [None if f is None else [celda(x) for x in f] for f in filas]
    w = [len(h) for h in headers]
    for f in filas:
        if f:
            for i, x in enumerate(f):
                w[i] = max(w[i], len(x))

    def regla(l, m, r):
        return indent + l + m.join("─" * (x + 2) for x in w) + r

    def fila(vals):
        return indent + "│" + "│".join(f" {v:<{w[i]}} " for i, v in enumerate(vals)) + "│"

    out = [regla("┌", "┬", "┐"), fila(headers), regla("├", "┼", "┤")]
    for f in filas:
        out.append(regla("├", "┼", "┤") if f is None else fila(f))
    out.append(regla("└", "┴", "┘"))
    print("\n".join(out))


def fmt_quad(t):
    return "(" + ", ".join(celda(x) for x in t) + ")"


def fmt_val(v):
    if v is None:
        return "— (sin valor)"
    if isinstance(v, str):
        return f'"{v}"'
    return str(v)


def fmt_recursos(r):
    if not r:
        return "—"
    return (f"locales int={r['local_int']} float={r['local_float']} · "
            f"temporales int={r['temp_int']} float={r['temp_float']}")


def segmento(d):
    """Dirección -> (zona, tipo, índice) o (None, None, None) si no es dirección."""
    if not isinstance(d, int) or isinstance(d, bool):
        return None, None, None
    base = d // VMm.TAMANO_SEGMENTO * VMm.TAMANO_SEGMENTO
    if base not in SEGMENTO_DE_BASE:
        return None, None, None
    zona, tipo = SEGMENTO_DE_BASE[base]
    return zona, tipo, d % VMm.TAMANO_SEGMENTO


# ═══════════════════════════════════════════════════════════════════════
#  FASE 1 — Traza de compilación (envolviendo las clases del compilador)
# ═══════════════════════════════════════════════════════════════════════

T = SimpleNamespace(activa=False, pilas=False, en_param=False)

ESTILO_EVENTO = {
    "FUNC": magenta, "SCOPE": azul, "VAR": verde, "PARAM": verde, "TEMP": cian,
    "CTE": cian, "QUAD": amarillo, "RELLENO": amarillo, "SALTO": azul,
    "CIERRE": magenta, "PILAS": tenue,
}


def linea_actual():
    try:
        return P.lexer.lineno
    except Exception:
        return "?"


def ev(tag, msg):
    if not T.activa:
        return
    estilo = ESTILO_EVENTO.get(tag, str)
    print(f"  {tenue(f'L{linea_actual():>3}')} │ {estilo(f'{tag:<7}')} │ {msg}")


def nom(d):
    """Nombre legible de una dirección en este momento de la compilación."""
    if P.mem is not None and isinstance(d, int) and d in P.mem.nombres:
        return P.mem.nombres[d]
    return str(d)


def estado_pilas(gen):
    po = " ".join(gen.POper) or "∅"
    pi = " ".join(nom(x) for x in gen.PilaO) or "∅"
    pt = " ".join(gen.PTipos) or "∅"
    return f"POper[ {po} ]  PilaO[ {pi} ]  PTipos[ {pt} ]"


def parche(cls, nombre):
    """Reemplaza cls.nombre por fn(original, self, *args)."""
    def deco(fn):
        original = getattr(cls, nombre)

        def envoltura(self, *a, **k):
            return fn(original, self, *a, **k)
        envoltura.__name__ = nombre
        setattr(cls, nombre, envoltura)
        return fn
    return deco


# ---- Directorio de funciones / tablas de variables ----

@parche(S.FunctionDirectory, "add_function")
def _add_function(orig, self, name, rt):
    orig(self, name, rt)
    ev("FUNC", f"directorio + {negrita(name)} (retorna {rt})   "
               f"directorio = [{', '.join(self.functions)}]")


@parche(S.FunctionDirectory, "set_scope")
def _set_scope(orig, self, name):
    orig(self, name)
    ev("SCOPE", f"scope actual = {negrita(name)}  (variables nuevas van al segmento local)")


@parche(S.FunctionDirectory, "reset_scope")
def _reset_scope(orig, self):
    orig(self)
    ev("SCOPE", f"scope actual = {negrita(GLOBAL)}")


@parche(S.FunctionDirectory, "add_param")
def _add_param(orig, self, *a):
    T.en_param = True
    try:
        orig(self, *a)
    finally:
        T.en_param = False


@parche(S.VariableTable, "add")
def _vt_add(orig, self, name, var_type, address):
    orig(self, name, var_type, address)
    tag, extra = "VAR", ""
    if T.en_param:
        k = len(P.func_dir.functions[self.scope_name]["param_types"]) + 1
        tag, extra = "PARAM", f"   (parámetro #{k})"
    elif self.scope_name == GLOBAL and P.func_dir and name in P.func_dir.functions:
        extra = "   ← variable global de retorno de la función"
    ev(tag, f"tabla[{self.scope_name}] + {negrita(name)} : {var_type} @ {address}{extra}")


# ---- Memoria virtual ----

@parche(VMm.VirtualMemory, "constante")
def _constante(orig, self, valor, tipo):
    nueva = (valor, tipo) not in self.constantes
    d = orig(self, valor, tipo)
    if nueva:
        ev("CTE", f"tabla de constantes + {self.nombres[d]} ({tipo}) @ {d}")
    return d


@parche(VMm.VirtualMemory, "cerrar_funcion")
def _cerrar_funcion(orig, self):
    r = orig(self)
    fd = P.func_dir
    nombre = fd.current_scope if fd.current_scope != GLOBAL else "main"
    ev("CIERRE", f"fin de {negrita(nombre)} → tamaño del registro: {fmt_recursos(r)}"
                 f"  (se reinician contadores local/temp)")
    if T.activa and nombre in fd.functions:
        imprimir_tabla_vars(fd.functions[nombre]["variable_table"], indent="              ")
    return r


# ---- Generador de cuádruplos ----

@parche(Q.QuadrupleGenerator, "new_temp")
def _new_temp(orig, self, tipo):
    d = orig(self, tipo)
    ev("TEMP", f"Avail → {negrita(self.memoria.nombres[d])} @ {d} ({tipo})")
    return d


def _legible_pendiente(q):
    t = list(q.as_legible())
    if q.operador in ("GOTO", "GOTOF") and q.resultado is None:
        t[3] = "?"
    return fmt_quad(t)


@parche(Q.QuadrupleGenerator, "add_quad")
def _add_quad(orig, self, op, izq, der, res):
    i = orig(self, op, izq, der, res)
    q = self.quads[i]
    ev("QUAD", f"{negrita(f'#{i:<3}')} {_legible_pendiente(q):<28} {tenue('≡ ' + fmt_quad(q.as_tuple()))}")
    return i


@parche(Q.QuadrupleGenerator, "fill_quad")
def _fill_quad(orig, self, indice, valor):
    orig(self, indice, valor)
    ev("RELLENO", f"#{indice} ← destino {negrita(valor)}   queda {fmt_quad(self.quads[indice].as_legible())}")


@parche(Q.QuadrupleGenerator, "push_salto")
def _push_salto(orig, self, indice):
    orig(self, indice)
    ev("SALTO", f"push {indice:<4} PSaltos = {self.PSaltos}")


@parche(Q.QuadrupleGenerator, "pop_salto")
def _pop_salto(orig, self):
    r = orig(self)
    ev("SALTO", f"pop  {r:<4} PSaltos = {self.PSaltos}")
    return r


def _parche_pila(nombre, describir):
    @parche(Q.QuadrupleGenerator, nombre)
    def _(orig, self, *a):
        r = orig(self, *a)
        if T.pilas:
            ev("PILAS", f"{describir(a, r):<14} {estado_pilas(self)}")
        return r


_parche_pila("push_operand", lambda a, r: f"push {nom(a[0])}")
_parche_pila("pop_operand", lambda a, r: f"pop  {nom(r[0])}")
_parche_pila("push_operator", lambda a, r: f"push op {a[0]}")
_parche_pila("pop_operator", lambda a, r: f"pop  op {r}")
_parche_pila("push_fondo_falso", lambda a, r: "push fondo (")
_parche_pila("pop_fondo_falso", lambda a, r: "pop  fondo (")


# ═══════════════════════════════════════════════════════════════════════
#  Resumen de compilación
# ═══════════════════════════════════════════════════════════════════════

def imprimir_tabla_vars(vt, indent="  "):
    filas = []
    for v in vt.variables.values():
        zona, _, _ = segmento(v["address"])
        filas.append([v["name"], v["type"], v["address"], zona])
    if filas:
        tabla(["Nombre", "Tipo", "Dirección", "Segmento"], filas, indent)
    else:
        print(indent + tenue("(tabla vacía)"))


def rangos_por_scope(gen, fd):
    """Qué cuádruplos pertenecen a cada función y a main: nombre -> (inicio, fin)."""
    quads = gen.quads
    rangos = {}
    for n, f in fd.functions.items():
        a = f["start_quad"]
        if a is None:
            continue
        b = next((i for i in range(a, len(quads)) if quads[i].operador == "ENDFUNC"), len(quads) - 1)
        rangos[n] = (a, b)
    if quads and quads[0].operador == "GOTO" and quads[0].resultado is not None:
        a = quads[0].resultado
        b = next((i for i in range(a, len(quads)) if quads[i].operador == "END"), len(quads) - 1)
        rangos["main"] = (a, b)
    return rangos


def scope_de_quad(i, rangos):
    for n, (a, b) in rangos.items():
        if a <= i <= b:
            return n
    return "—"


def mapas_de_nombres(gen, fd, mem, rangos):
    """Por scope: dirección -> nombre. Las locales/temporales se reutilizan entre
    funciones, así que cada función tiene su propio mapa."""
    base = {d: n for d, n in mem.nombres.items() if segmento(d)[0] in ("global", "cte")}
    mapas = {}
    for s, (a, b) in rangos.items():
        m = dict(base)
        for q in gen.quads[a:b + 1]:
            m.update(q.nombres)
        if s in fd.functions:
            for v in fd.functions[s]["variable_table"].variables.values():
                m[v["address"]] = v["name"]
        mapas[s] = m
    return base, mapas


def imprimir_cuadruplos(gen, fd):
    rangos = rangos_por_scope(gen, fd)
    filas, anterior = [], None
    for i, q in enumerate(gen.quads):
        s = scope_de_quad(i, rangos)
        if anterior is not None and s != anterior:
            filas.append(None)
        anterior = s
        filas.append([i, s, *q.as_legible(), *q.as_tuple()[1:]])
    tabla(["#", "Scope", "op", "izq", "der", "res", "izq@", "der@", "res@"], filas)


def resumen_compilacion(gen, fd, mem):
    banner("RESUMEN DE COMPILACIÓN")

    subtitulo("Directorio de funciones")
    rangos = rangos_por_scope(gen, fd)
    filas = []
    for n, f in fd.functions.items():
        params = ", ".join(f"{t}@{d}" for t, d in zip(f["param_types"], f["param_addresses"])) or "—"
        ret = fd.global_table.get(n)["address"] if f["return_type"] != "void" else "—"
        fin = rangos.get(n, (None, None))[1]
        filas.append([n, f["return_type"], params, f["start_quad"], fin, ret,
                      "sí" if f["has_return"] else "no", fmt_recursos(f["resources"])])
    if "main" in rangos:
        filas.append(["main", "—", "—", rangos["main"][0], rangos["main"][1], "—", "—",
                      fmt_recursos(fd.main_resources)])
    tabla(["Función", "Retorno", "Parámetros (tipo@dir)", "Inicio", "Fin", "Var. retorno",
           "return", "Tamaño del registro (ERA)"], filas)

    subtitulo("Tabla de variables: global")
    imprimir_tabla_vars(fd.global_table)
    for n, f in fd.functions.items():
        subtitulo(f"Tabla de variables: {n}")
        imprimir_tabla_vars(f["variable_table"])

    subtitulo("Tabla de constantes")
    filas = [[d, fmt_val(v) if t == "string" else v, t]
             for (v, t), d in sorted(mem.constantes.items(), key=lambda x: x[1])]
    tabla(["Dirección", "Valor", "Tipo"], filas) if filas else print(tenue("  (vacía)"))

    subtitulo("Uso de memoria global")
    print(f"  int: {mem.contadores[('global', 'int')]}   float: {mem.contadores[('global', 'float')]}")

    subtitulo(f"Cuádruplos ({len(gen.quads)})")
    imprimir_cuadruplos(gen, fd)


# ═══════════════════════════════════════════════════════════════════════
#  FASE 2 — Máquina virtual trazada
# ═══════════════════════════════════════════════════════════════════════

class MaquinaTrazada(MV.MaquinaVirtual):
    def __init__(self, obj, gen, fd, mem, entradas=None, max_pasos=100000):
        super().__init__(obj)
        self.gen = gen
        self.rangos = rangos_por_scope(gen, fd)
        self.base_nombres, self.mapas = mapas_de_nombres(gen, fd, mem, self.rangos)
        self.entradas = list(entradas or [])
        self.max_pasos = max_pasos
        self.pasos = 0
        self.salida = []
        self._lecturas, self._escrituras = [], []

    # ---- nombres ----

    def nombre(self, d, scope, ip=None):
        if ip is not None and d in self.gen.quads[ip].nombres:
            return self.gen.quads[ip].nombres[d]
        return self.mapas.get(scope, {}).get(d) or self.base_nombres.get(d) or str(d)

    def etiqueta(self, d, scope, ip=None):
        return f"{self.nombre(d, scope, ip)}@{d}"

    def pila_str(self):
        return " ▸ ".join(r.nombre for r in self.pila_ejecucion)

    # ---- memoria instrumentada ----

    def leer(self, direccion):
        v = super().leer(direccion)
        self._lecturas.append((direccion, v))
        return v

    def escribir(self, direccion, valor, registro=None):
        super().escribir(direccion, valor, registro)
        memoria, tipo, indice = self._ubicar(direccion, registro)
        self._escrituras.append((direccion, memoria.datos[tipo][indice], registro or self.pila_ejecucion[-1]))

    # ---- volcados ----

    def imprimir_registro(self, reg, titulo, indent="      "):
        if titulo:
            print(indent + negrita(titulo))
        filas = []
        for zona, memoria in (("local", reg.local), ("temp", reg.temp)):
            for tipo, arr in memoria.datos.items():
                for i, v in enumerate(arr):
                    d = VMm.BASES[(zona, tipo)] + i
                    filas.append([zona, d, self.nombre(d, reg.nombre), tipo, fmt_val(v)])
        if filas:
            tabla(["Segmento", "Dir", "Nombre", "Tipo", "Valor"], filas, indent)
        else:
            print(indent + tenue("(sin locales ni temporales)"))

    def imprimir_globales(self, indent="  "):
        filas = []
        for tipo, arr in self.globales.datos.items():
            for i, v in enumerate(arr):
                d = VMm.BASES[("global", tipo)] + i
                filas.append([d, self.base_nombres.get(d, "?"), tipo, fmt_val(v)])
        tabla(["Dir", "Nombre", "Tipo", "Valor"], filas, indent) if filas else print(indent + tenue("(sin globales)"))

    # ---- un paso ----

    def paso(self):
        ip = self.ip
        op, izq, der, res = self.cuadruplos[ip]
        q = self.gen.quads[ip]
        reg = self.pila_ejecucion[-1]
        scope = reg.nombre

        self.pasos += 1
        if self.max_pasos and self.pasos > self.max_pasos:
            raise MV.ErrorEjecucion(f"Se superó el límite de {self.max_pasos} pasos (¿ciclo infinito?).")

        print(f"\n{negrita(f'▶ paso {self.pasos:<4}')} {amarillo(f'#{ip:<3}')} "
              f"{tenue('[' + scope + ']')}  {negrita(fmt_quad(q.as_legible()))}  {tenue('≡ ' + fmt_quad((op, izq, der, res)))}")

        self._lecturas.clear()
        self._escrituras.clear()
        buf = io.StringIO()
        try:
            if op == "READ":
                continuar = self._paso_read(res, scope, ip)
            else:
                with contextlib.redirect_stdout(buf):
                    continuar = super().paso()
        except Exception:
            self._imprimir_accesos(scope, ip)
            raise

        self._detalle(op, izq, der, res, ip, scope, reg, buf.getvalue())
        return continuar

    def _paso_read(self, res, scope, ip):
        tipo = segmento(res)[1]
        destino = self.etiqueta(res, scope, ip)
        if self.entradas:
            texto = self.entradas.pop(0)
            print(f"      ⌨  entrada para {destino} ({tipo}), tomada de --entradas: {negrita(texto)}")
            original = builtins.input
            builtins.input = lambda *a: texto
            try:
                return super().paso()
            finally:
                builtins.input = original
        print(f"      ⌨  escribe un valor {tipo} para {destino}: ", end="", flush=True)
        return super().paso()

    def _imprimir_accesos(self, scope, ip):
        if self._lecturas:
            lee = ", ".join(f"cte {fmt_val(v)}" if segmento(d)[0] == "cte"
                            else f"{self.etiqueta(d, scope, ip)} = {fmt_val(v)}"
                            for d, v in self._lecturas)
            print(f"      lee     {lee}")
        for d, v, r in self._escrituras:
            print(f"      escribe {negrita(self.etiqueta(d, r.nombre, ip))} ← {verde(fmt_val(v))}"
                  + (tenue(f"   (en el registro de {r.nombre})") if r is not self.pila_ejecucion[-1] else ""))

    def _detalle(self, op, izq, der, res, ip, scope, reg, impreso):
        if op in self.ARITMETICOS or op in ("/", "=", "READ"):
            self._imprimir_accesos(scope, ip)

        elif op == "GOTO":
            print(f"      salto incondicional → #{res}")

        elif op == "GOTOF":
            (d, v), = self._lecturas
            if v == 0:
                print(f"      {self.etiqueta(d, scope, ip)} = {v} → {rojo('FALSO')}, salta a #{res}")
            else:
                print(f"      {self.etiqueta(d, scope, ip)} = {v} → {verde('VERDADERO')}, sigue en #{ip + 1}")

        elif op == "PRINT":
            texto = impreso.rstrip("\n")
            self.salida.append(texto)
            print(f"      {self.etiqueta(res, scope, ip)}  {cian('SALIDA ⟶')} {negrita('«' + texto + '»')}")

        elif op == "ERA":
            nuevo = self.pendientes[-1]
            print(f"      {verde('SE CREA')} registro de activación de {negrita(res)} (pendiente hasta GOSUB)")
            print(f"      tamaño: {fmt_recursos(self.funciones[res]['recursos'])}")
            print(f"      pendientes: [{', '.join(r.nombre for r in self.pendientes)}]")

        elif op == "PARAM":
            (d_arg, v), = self._lecturas
            d_par, v_par, r = self._escrituras[0]
            print(f"      argumento #{res}: {self.etiqueta(d_arg, scope, ip)} = {fmt_val(v)}  →  "
                  f"parámetro {negrita(self.etiqueta(d_par, r.nombre))} del registro nuevo de {r.nombre}")

        elif op == "GOSUB":
            nuevo = self.pila_ejecucion[-1]
            print(f"      {verde('SE ACTIVA')} registro de {negrita(nuevo.nombre)}; al terminar regresa a #{nuevo.regreso}")
            print(f"      salta a #{res} (inicio de {nuevo.nombre})")
            print(f"      pila de ejecución: {negrita(self.pila_str())}  (profundidad {len(self.pila_ejecucion)})")
            self.imprimir_registro(nuevo, f"Registro de {nuevo.nombre} al entrar:")

        elif op in ("RETURN", "ENDFUNC"):
            if op == "RETURN":
                (d, v), = self._lecturas
                d_ret, v_ret, _ = self._escrituras[0]
                print(f"      valor de retorno {self.etiqueta(d, scope, ip)} = {fmt_val(v)}  →  "
                      f"{negrita(self.etiqueta(d_ret, scope))} (global)")
            self.imprimir_registro(reg, f"Registro de {reg.nombre} justo antes de destruirse:")
            print(f"      {rojo('SE DESTRUYE')} registro de {negrita(reg.nombre)}; regresa a #{reg.regreso}")
            print(f"      pila de ejecución: {negrita(self.pila_str())}  (profundidad {len(self.pila_ejecucion)})")

        elif op == "END":
            print(f"      {negrita('FIN DEL PROGRAMA')}")


# ═══════════════════════════════════════════════════════════════════════
#  Programa principal
# ═══════════════════════════════════════════════════════════════════════

def mostrar_fuente(codigo):
    banner("PROGRAMA FUENTE")
    for i, l in enumerate(codigo.splitlines(), 1):
        print(f"  {tenue(f'{i:>3}')} │ {l}")


def estado_parcial():
    """Lo que alcanzó a construirse antes de un error de compilación."""
    if P.func_dir is not None:
        subtitulo("Directorio de funciones (parcial)")
        if not P.func_dir.functions:
            print(tenue("  (sin funciones)"))
        for n, f in P.func_dir.functions.items():
            print(f"  {n}: retorna {f['return_type']}, params {f['param_types']}")
        subtitulo("Tabla global (parcial)")
        imprimir_tabla_vars(P.func_dir.global_table)
    if P.gen is not None and P.gen.quads:
        subtitulo("Cuádruplos generados hasta el error")
        tabla(["#", "op", "izq", "der", "res"],
              [[i, *q.as_legible()] for i, q in enumerate(P.gen.quads)])


def main():
    global COLOR
    ap = argparse.ArgumentParser(description="Prueba de escritorio de compilación y ejecución de BabyDuck.")
    ap.add_argument("fuente", help="archivo del programa BabyDuck")
    ap.add_argument("--fase", choices=["todo", "compilacion", "ejecucion"], default="todo",
                    help="compilacion: sin ejecutar; ejecucion: sin la traza evento por evento de compilación")
    ap.add_argument("--pilas", action="store_true", help="mostrar POper/PilaO/PTipos en cada push/pop")
    ap.add_argument("--entradas", nargs="*", default=[], help="valores para read(), en orden")
    ap.add_argument("--max-pasos", type=int, default=100000, help="límite de pasos de ejecución (0 = sin límite)")
    ap.add_argument("--obj", help="también guardar el código objeto en este archivo .json")
    ap.add_argument("--sin-color", action="store_true")
    args = ap.parse_args()

    COLOR = sys.stdout.isatty() and not args.sin_color

    with open(args.fuente, encoding="utf-8") as f:
        codigo = f.read()
    mostrar_fuente(codigo)

    # ---------- FASE 1 ----------
    banner("FASE 1 · COMPILACIÓN" + ("" if args.fase != "ejecucion" else "  (traza omitida)"))
    if args.fase != "ejecucion":
        print(tenue("  L = línea aproximada del fuente (el parser puede ir un token adelante)\n"))
    T.activa = args.fase != "ejecucion"
    T.pilas = args.pilas
    try:
        gen = P.parse(codigo)
    except (S.SemanticError, SyntaxError, ValueError) as e:
        T.activa = False
        print("\n" + rojo(f"✖ ERROR DE COMPILACIÓN: {e}"))
        estado_parcial()
        sys.exit(1)
    finally:
        T.activa = False

    fd, mem = P.func_dir, P.mem
    if args.fase != "ejecucion":
        print("\n  " + verde("✔ Compilación correcta.") +
              ("  " + verde("Pilas vacías al final.") if gen.stacks_empty()
               else "  " + rojo(f"Pilas NO vacías al final: {estado_pilas(gen)}")))
        if gen.PSaltos:
            print("  " + rojo(f"PSaltos NO vacía al final: {gen.PSaltos}"))

    resumen_compilacion(gen, fd, mem)

    obj = construir_obj(gen, fd)
    if args.obj:
        with open(args.obj, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2, ensure_ascii=False)
        print(f"\n  Código objeto guardado en {args.obj}")

    if args.fase == "compilacion":
        return

    # ---------- FASE 2 ----------
    banner("FASE 2 · EJECUCIÓN")
    vm = MaquinaTrazada(obj, gen, fd, mem, args.entradas, args.max_pasos)
    print(f"  Memoria global creada: int={obj['globales']['int']} float={obj['globales']['float']}")
    print(f"  Constantes cargadas: {len(obj['constantes'])}")
    print(f"  {verde('SE CREA')} registro de {negrita('main')}: {fmt_recursos(obj['main'])}")
    print(f"  pila de ejecución: {negrita(vm.pila_str())}")

    try:
        vm.ejecutar()
    except Exception as e:
        print("\n" + rojo(f"✖ ERROR DE EJECUCIÓN en el cuádruplo #{vm.ip}: {type(e).__name__}: {e}"))
        print(f"  pila de ejecución: {vm.pila_str()}")
        vm.imprimir_registro(vm.pila_ejecucion[-1], f"Registro activo ({vm.pila_ejecucion[-1].nombre}):", "  ")
        subtitulo("Memoria global")
        vm.imprimir_globales()
        sys.exit(1)

    banner("ESTADO FINAL")
    subtitulo("Memoria global")
    vm.imprimir_globales()
    subtitulo("Registro de main")
    vm.imprimir_registro(vm.pila_ejecucion[-1], "", "  ")
    subtitulo(f"Salida del programa  ({vm.pasos} pasos ejecutados)")
    for linea in vm.salida:
        print(f"  {linea}")


if __name__ == "__main__":
    main()
