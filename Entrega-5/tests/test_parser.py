"""
Corre los casos de casos/ contra scanner.py + parser.py.

Estructura esperada:
    proyecto/
        scanner.py
        parser.py
        tests/
            test_parser.py
            casos/
                validos/            -> no debe lanzar nada
                error_lexico/       -> debe lanzar ValueError (scanner)
                error_sintactico/   -> debe lanzar SyntaxError (p_error)

Uso (desde proyecto/):
    pytest tests -v        # resultado por caso
    pytest tests -v -s     # ademas imprime el mensaje de error de cada caso invalido

Nota: con Python < 3.10, 'import parser' puede agarrar el modulo parser de la stdlib.
"""
import sys
from pathlib import Path

from compilador.semantics import SemanticError


import pytest

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS.parent))

from compilador.parser import parse

CASOS = TESTS / "casos"


def casos(carpeta):
    return sorted((CASOS / carpeta).glob("*.txt"))


def parsear(ruta):
    texto = ruta.read_text(encoding="utf-8")  # modo texto: convierte CRLF a LF
    return parse(texto)


@pytest.mark.parametrize("ruta", casos("validos"), ids=lambda p: p.stem)
def test_valido(ruta):
    parsear(ruta)


@pytest.mark.parametrize("ruta", casos("error_lexico"), ids=lambda p: p.stem)
def test_error_lexico(ruta):
    with pytest.raises(ValueError) as err:
        parsear(ruta)
    print(f"\n  {ruta.stem}: {err.value}")


@pytest.mark.parametrize("ruta", casos("error_sintactico"), ids=lambda p: p.stem)
def test_error_sintactico(ruta):
    with pytest.raises(SyntaxError) as err:
        parsear(ruta)
    print(f"\n  {ruta.stem}: {err.value}")

@pytest.mark.parametrize("ruta", casos("error_semantico"), ids=lambda p: p.stem)
def test_error_semantico(ruta):
    with pytest.raises(SemanticError) as err:
        parsear(ruta)
    print(f"\n  {ruta.stem}: {err.value}")  