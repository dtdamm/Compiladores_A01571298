"""
Estructuras de soporte para la generación de cuádruplos.

Solo contiene las pilas, la fila de cuádruplos y el generador de temporales.
La lógica de traducción (puntos neurálgicos, cubo semántico, etc.) va en las
acciones de PLY que usen esta clase.
"""

from dataclasses import dataclass, field
from typing import Any, List, Optional, Tuple
from compilador.semantics import SemanticError


FONDO_FALSO = "("
# Operadores cuyo "resultado" es un número de cuádruplo o de parámetro, no una dirección
NO_TRADUCIR_RESULTADO = ("GOTO", "GOTOF", "GOSUB", "PARAM")


@dataclass
class Quadruple:
    operador: Any
    operando_izq: Any = None
    operando_der: Any = None
    resultado: Any = None
    nombres: dict = field(default_factory=dict)  # dirección -> nombre, al momento de generarlo

    def as_tuple(self) -> tuple:
        """El cuádruplo con direcciones (lo que ejecutará la máquina virtual)."""
        return (self.operador, self.operando_izq, self.operando_der, self.resultado)

    def as_legible(self) -> tuple:
        """El mismo cuádruplo con nombres, para leerlo y para los tests."""
        def n(x):
            return self.nombres.get(x, x)
        res = self.resultado if self.operador in NO_TRADUCIR_RESULTADO else n(self.resultado)
        return (self.operador, n(self.operando_izq), n(self.operando_der), res)


class QuadrupleGenerator:
    def __init__(self, memoria) -> None:
        self.POper: List[str] = []    # operadores pendientes (incluye fondo falso '(')
        self.PilaO: List[Any] = []    # operandos: variables, constantes o temporales
        self.PTipos: List[str] = []   # tipos, en paralelo con PilaO
        self.quads: List[Quadruple] = []  # fila de cuádruplos; índice = número de cuádruplo
        self.PSaltos: List[int] = []  # saltos pendientes de rellenar (índices de cuádruplos)
        self.PLlamadas: List[dict] = []   # llamadas a función en curso (permite llamadas anidadas)
        self._temp_count: int = 0     # Avail
        self.memoria = memoria

    # ---------- Operandos (PilaO + PTipos) ----------

    def push_operand(self, nombre: Any, tipo: str) -> None:
        self.PilaO.append(nombre)
        self.PTipos.append(tipo)

    def pop_operand(self) -> Tuple[Any, str]:
        if not self.PilaO:
            raise SemanticError("pop_operand: PilaO vacía")
        return self.PilaO.pop(), self.PTipos.pop()

    # ---------- Operadores (POper) ----------

    def push_operator(self, op: str) -> None:
        self.POper.append(op)

    def pop_operator(self) -> str:
        if not self.POper:
            raise SemanticError("pop_operator: POper vacía")
        return self.POper.pop()

    def top_operator(self) -> Optional[str]:
        return self.POper[-1] if self.POper else None

    # ---------- Fondo falso ----------

    def push_fondo_falso(self) -> None:
        self.POper.append(FONDO_FALSO)

    def pop_fondo_falso(self) -> None:
        top = self.top_operator()
        if top != FONDO_FALSO:
            raise SemanticError(
                f"pop_fondo_falso: se esperaba '{FONDO_FALSO}' en el tope de POper, "
                f"se encontró {top!r}"
            )
        self.POper.pop()

    # ---------- Temporales (Avail) ----------

    def new_temp(self,tipo:str) -> str:
        """Pide una dirección temporal del tipo indicado; su nombre legible es t1, t2..."""
        self._temp_count += 1
        return self.memoria.asignar("temp", tipo, f"t{self._temp_count}")

    # ---------- Fila de cuádruplos ----------

    def add_quad(self, op: Any, izq: Any, der: Any, res: Any) -> int:
        """Agrega el cuádruplo y guarda los nombres de sus direcciones en ese momento."""
        nombres = {d: self.memoria.nombres[d] for d in (izq, der, res)
                    if isinstance(d, int) and d in self.memoria.nombres}
        self.quads.append(Quadruple(op, izq, der, res, nombres))
        return len(self.quads) - 1

    def fill_quad(self, indice: int, valor: Any) -> None:
        if not 0 <= indice < len(self.quads):
            raise SemanticError(
                f"fill_quad: índice {indice} fuera de rango (0..{len(self.quads) - 1})"
            )
        self.quads[indice].resultado = valor

    def next_quad(self) -> int:
        return len(self.quads)

    # ---------- Depuración ----------

    def stacks_empty(self) -> bool:
        return not self.POper and not self.PilaO and not self.PTipos

    def format_quads(self, legible: bool = False) -> str:
        def s(x: Any) -> str:
            return "_" if x is None else str(x)

        tuplas = [q.as_legible() if legible else q.as_tuple() for q in self.quads]
        rows = [(str(i), *(s(x) for x in t)) for i, t in enumerate(tuplas)]

        header = ("#", "op", "izq", "der", "res")
        widths = [max(len(r[c]) for r in [header, *rows]) for c in range(5)]
        fmt = "  ".join(f"{{:<{w}}}" for w in widths)

        lines = [fmt.format(*header), fmt.format(*("-" * w for w in widths))]
        lines += [fmt.format(*r) for r in rows]
        return "\n".join(lines)

    def __str__(self) -> str:
        return self.format_quads()
    
        # ---------- Saltos ----------

    def push_salto(self, indice: int) -> None:
        """Guarda el índice de un cuádruplo cuyo destino falta rellenar (o un punto de regreso)."""
        self.PSaltos.append(indice)

    def pop_salto(self) -> int:
        """Saca el último salto pendiente."""
        if not self.PSaltos:
            raise SemanticError("pop_salto: PSaltos vacía")
        return self.PSaltos.pop()
    
