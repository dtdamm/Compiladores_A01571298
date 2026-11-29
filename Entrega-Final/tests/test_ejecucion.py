"""
Corre los programas de casos/ejecucion/ en la máquina virtual y compara lo que imprimen.

Cada programa (.bduck o .txt) trae la entrada y la salida esperadas en comentarios del
lenguaje (el scanner los ignora), una por línea y en orden:
    merm entrada: 5            -> lo que el programa lee con read
    merm salida: 120           -> cada línea que debe imprimir

Uso (desde la raíz del proyecto):
    pytest tests/test_ejecucion.py -v
"""
import sys
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS.parent))

from compilador import parser
from obj import construir_obj
from virt_machine import MaquinaVirtual

CASOS = TESTS / "casos" / "ejecucion"
EXTENSIONES = ("*.bduck", "*.txt")


def casos():
    return sorted(ruta for ext in EXTENSIONES for ruta in CASOS.glob(ext))


def esperado(texto, etiqueta):
    """Valores de las líneas 'merm <etiqueta>: ...', en orden."""
    prefijo = f"merm {etiqueta}:"
    return [linea.strip().removeprefix(prefijo).strip()
            for linea in texto.splitlines() if linea.strip().startswith(prefijo)]


@pytest.mark.parametrize("ruta", casos(), ids=lambda p: p.stem)
def test_ejecucion(ruta, monkeypatch, capsys):
    texto = ruta.read_text(encoding="utf-8")
    entradas = iter(esperado(texto, "entrada"))
    salidas = esperado(texto, "salida")
    assert salidas, f"{ruta.name} no trae ningún 'merm salida:'"

    # read() toma los valores de las líneas 'merm entrada:' en lugar del teclado
    monkeypatch.setattr("builtins.input", lambda *args: next(entradas))

    gen = parser.parse(texto)
    MaquinaVirtual(construir_obj(gen, parser.func_dir)).ejecutar()

    # Se comparan sin espacios al inicio ni al final de cada línea (los textos de los prints
    # pueden traer espacios de sobra, y los comentarios merm no los conservan)
    salida = [linea.strip() for linea in capsys.readouterr().out.splitlines()]
    assert salida == [linea.strip() for linea in salidas]