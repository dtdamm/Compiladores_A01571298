"""
Corre los casos de casos/cuadruplos/ y compara los cuádruplos generados.

Estructura esperada:
    proyecto/
        scanner.py
        parser.py
        quadruples.py
        tests/
            test_cuadruplos.py
            casos/
                cuadruplos/     -> programas con lo esperado en comentarios

Cada .txt es un programa válido. Lo esperado va en comentarios del lenguaje
(merm ...), así que el scanner los ignora:
    merm cuad: ("*", "B", "C", "t1")   -> cuádruplo esperado, en orden
    merm pila: ("t3", "int")           -> (operando, tipo) que queda en PilaO/PTipos

La asignación todavía no genera el cuádruplo "=", así que el resultado de cada
expresión se queda en PilaO; con varias asignaciones se acumulan en orden.

Uso (desde proyecto/):
    pytest tests/test_cuadruplos.py -v
"""
import ast
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS.parent))

from compilador.parser import parse

CASOS = TESTS / "casos"


def casos(carpeta):
    return sorted((CASOS / carpeta).glob("*.txt"))


def esperado(texto):
    """Saca de los comentarios las filas de cuádruplos y el contenido final de la pila."""
    cuads, pila = [], []
    for linea in texto.splitlines():
        linea = linea.strip()
        if linea.startswith("merm cuad:"):
            cuads.append(ast.literal_eval(linea.removeprefix("merm cuad:").strip()))
        elif linea.startswith("merm pila:"):
            pila.append(ast.literal_eval(linea.removeprefix("merm pila:").strip()))
    return cuads, pila

@pytest.mark.parametrize("ruta", casos("cuadruplos"), ids=lambda p: p.stem)
def test_cuadruplos(ruta):
    texto = ruta.read_text(encoding="utf-8")  # modo texto: convierte CRLF a LF
    cuads, pila = esperado(texto)
    assert cuads, f"{ruta.name} no trae ningún 'merm cuad:'"

    gen = parse(texto)

    # comparar contra la versión legible (nombres en lugar de direcciones)
    assert [q.as_legible() for q in gen.quads] == cuads
    assert list(zip(gen.PilaO, gen.PTipos)) == pila    # sin 'merm pila:', verifica que PilaO quede vacía
    assert gen.POper == []
