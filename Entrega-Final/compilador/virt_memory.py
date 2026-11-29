"""Asignación de direcciones virtuales en compilación y tabla de constantes."""

from compilador.semantics import SemanticError

TAMANO_SEGMENTO = 1000

# Dirección inicial de cada segmento: (segmento, tipo) -> base
BASES = {
    ("global", "int"): 1000, ("global", "float"): 2000,
    ("local", "int"): 3000,  ("local", "float"): 4000,
    ("temp", "int"): 5000,   ("temp", "float"): 6000,
    ("cte", "int"): 7000,    ("cte", "float"): 8000,   ("cte", "string"): 9000,
}


class VirtualMemory:
    """Reparte direcciones por segmento y guarda la tabla de constantes."""

    def __init__(self) -> None:
        """Todos los segmentos empiezan sin direcciones usadas."""
        self.contadores: dict = {segmento: 0 for segmento in BASES}
        self.constantes: dict = {}   # (valor, tipo) -> dirección
        self.nombres: dict = {}      # dirección -> nombre legible, para desplegar

    def asignar(self, segmento: str, tipo: str, nombre: str) -> int:
        """Regresa la siguiente dirección libre del segmento, error si se acabó."""
        clave = (segmento, tipo)
        usados = self.contadores[clave]
        if usados >= TAMANO_SEGMENTO:
            raise SemanticError(f"Se agotó el segmento {segmento} {tipo}.")
        self.contadores[clave] += 1
        direccion = BASES[clave] + usados
        self.nombres[direccion] = nombre
        return direccion

    def constante(self, valor, tipo: str) -> int:
        """Dirección de una constante, si es nueva, se le asigna una (una sola vez)."""
        clave = (valor, tipo)
        if clave not in self.constantes:
            nombre = f'"{valor}"' if tipo == "string" else str(valor)
            self.constantes[clave] = self.asignar("cte", tipo, nombre)
        return self.constantes[clave]

    def valor_de_constante(self, direccion: int):
        """Si la dirección es de una constante, regresa su valor, si no, None."""
        for (valor, _), d in self.constantes.items():
            if d == direccion:
                return valor
        return None

    def cerrar_funcion(self) -> dict:
        """Regresa cuántas locales y temporales usó la función y reinicia esos segmentos."""
        recursos = {}
        for segmento in ("local", "temp"):
            for tipo in ("int", "float"):
                recursos[f"{segmento}_{tipo}"] = self.contadores[(segmento, tipo)]
                self.contadores[(segmento, tipo)] = 0
        return recursos