import sys

from obj import compilar
from compilador.semantics import SemanticError
from virt_machine import ErrorEjecucion, ejecutar_obj


def main() -> None:
    if len(sys.argv) != 2:
        print("Uso: python main.py programa.txt")
        sys.exit(1)

    fuente = sys.argv[1]
    ruta_obj = fuente.rsplit(".", 1)[0] + ".obj.json"

    try:
        compilar(fuente, ruta_obj)
    except (ValueError, SyntaxError, SemanticError) as e:
        print(f"Error de compilación: {e}")
        sys.exit(1)

    try:
        ejecutar_obj(ruta_obj)             
    except ErrorEjecucion as e:
        print(f"Error de ejecución: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()