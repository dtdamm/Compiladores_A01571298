"""Máquina virtual con memoria de ejecución y ejecución de cuádruplos."""

from compilador.virt_memory import BASES, TAMANO_SEGMENTO
import operator
import json

SEGMENTOS = {base: clave for clave, base in BASES.items()}



class ErrorEjecucion(Exception):
    """Error al ejecutar el programa (división entre cero, variable sin valor, etc.)."""


class MemoriaEjecucion:
    """Bloque de memoria donde viven los valores: un arreglo por tipo de dato."""

    def __init__(self, tamanos: dict) -> None:
        # tamanos: {"int": n, "float": m, ...}
        self.datos = {tipo: [None] * n for tipo, n in tamanos.items()}

    def leer(self, tipo: str, indice: int):
        """Regresa el valor guardado en el arreglo del tipo indicado, en esa posición."""
        valor = self.datos[tipo][indice]
        if valor is None:
            raise ErrorEjecucion("Se usó una variable que no tiene valor.")
        return valor

    def escribir(self, tipo: str, indice: int, valor) -> None:
        """Guarda el valor en el arreglo del tipo indicado, en esa posición."""
        if tipo == "float":
            valor = float(valor)    
        self.datos[tipo][indice] = valor


class RegistroActivacion:
    """Memoria de una llamada: locales (incluye parámetros) y temporales."""

    def __init__(self, nombre: str, recursos: dict) -> None:
        self.nombre = nombre
        self.local = MemoriaEjecucion({"int": recursos["local_int"], "float": recursos["local_float"]})
        self.temp = MemoriaEjecucion({"int": recursos["temp_int"], "float": recursos["temp_float"]})
        self.regreso = None       # cuádruplo al que se regresa en ENDFUNC


class MaquinaVirtual:
    """Ejecuta los cuádruplos del obj."""

    ARITMETICOS = {
        "+": operator.add, "-": operator.sub, "*": operator.mul,
        ">": lambda a, b: int(a > b), "<": lambda a, b: int(a < b), "!=": lambda a, b: int(a != b),
    }

    def __init__(self, obj: dict) -> None:
        """Prepara la máquina con lo que generó el compilador (el obj)."""
        self.cuadruplos = obj["cuadruplos"]          # instrucciones a ejecutar, el índice es el número de cuádruplo
        self.funciones = obj["funciones"]            # por función: inicio, recursos, direcciones de parámetros y de retorno
        self.globales = MemoriaEjecucion(obj["globales"])          # variables globales (1000–2999), viven todo el programa
        self.constantes = self._cargar_constantes(obj["constantes"])  # constantes (7000–9999), cargadas una vez al inicio
        self.pila_ejecucion = [RegistroActivacion("main", obj["main"])]  # llamadas activas; el tope es la que se ejecuta (empieza con main)
        self.pendientes = []                         # registros creados por ERA que esperan su GOSUB (pila por llamadas anidadas)
        self.ip = 0                                  # apuntador de instrucción: cuádruplo que se ejecuta (empieza en el GOTO a main)
        
    # ---------- Memoria ----------

    @staticmethod
    def _segmento(direccion: int):
        """Dirección virtual -> (zona, tipo, índice)."""
        base = direccion // TAMANO_SEGMENTO * TAMANO_SEGMENTO
        zona, tipo = SEGMENTOS[base]
        return zona, tipo, direccion % TAMANO_SEGMENTO

    def _cargar_constantes(self, constantes: list) -> MemoriaEjecucion:
        tamanos = {"int": 0, "float": 0, "string": 0}
        for direccion, _valor in constantes:
            _zona, tipo, _indice = self._segmento(direccion)
            tamanos[tipo] += 1
        memoria = MemoriaEjecucion(tamanos)
        for direccion, valor in constantes:
            _zona, tipo, indice = self._segmento(direccion)
            memoria.datos[tipo][indice] = valor
        return memoria

    def _ubicar(self, direccion: int, registro=None):
        """Dirección virtual -> (memoria, tipo, índice)."""
        zona, tipo, indice = self._segmento(direccion)
        registro = registro or self.pila_ejecucion[-1]     # por defecto, la llamada activa
        if zona == "global":
            return self.globales, tipo, indice
        if zona == "cte":
            return self.constantes, tipo, indice
        if zona == "local":
            return registro.local, tipo, indice
        return registro.temp, tipo, indice

    def leer(self, direccion: int):
        memoria, tipo, indice = self._ubicar(direccion)
        return memoria.leer(tipo, indice)

    def escribir(self, direccion: int, valor, registro=None) -> None:
        memoria, tipo, indice = self._ubicar(direccion, registro)
        memoria.escribir(tipo, indice, valor)

    # ---------- Ejecución ----------
    def ejecutar(self) -> None:
        """Ejecuta cuádruplos hasta llegar a END."""
        while self.paso():
            pass
        
    def paso(self) -> bool:
            op, izq, der, res = self.cuadruplos[self.ip]
            siguiente = self.ip + 1
            if op in self.ARITMETICOS:
                self.escribir(res, self.ARITMETICOS[op](self.leer(izq), self.leer(der)))
            elif op == "/":
                divisor = self.leer(der)
                if divisor == 0:
                    raise ErrorEjecucion("División entre cero.")
                self.escribir(res, self.leer(izq) / divisor)
            elif op == "=":
                self.escribir(res, self.leer(izq))
            elif op == "GOTO":
                siguiente = res
            elif op == "PRINT":
                print(self.leer(res))
            elif op == "READ":
                _zona, tipo, _indice = self._segmento(res)
                texto = input()
                try:
                    valor = int(texto) if tipo == "int" else float(texto)
                except ValueError:
                    raise ErrorEjecucion(f"Se esperaba un valor {tipo} y se leyó '{texto}'.")
                self.escribir(res, valor)
            elif op == "GOTOF":
                if self.leer(izq) == 0:      # 0 = falso
                    siguiente = res
            elif op == "ERA":
                self.pendientes.append(RegistroActivacion(res, self.funciones[res]["recursos"]))
            elif op == "PARAM":
                valor = self.leer(izq)                       # se lee en la llamada activa (quien llama)
                registro = self.pendientes[-1]
                direccion = self.funciones[registro.nombre]["params"][res - 1]   # res empieza en 1
                self.escribir(direccion, valor, registro)    # se escribe en la caja pendiente
            elif op == "GOSUB":
                registro = self.pendientes.pop()
                registro.regreso = siguiente
                self.pila_ejecucion.append(registro)
                siguiente = res                              # res ya es el cuádruplo de inicio
            elif op == "RETURN":
                valor = self.leer(res)                       # se lee ANTES de destruir la caja
                registro = self.pila_ejecucion.pop()
                self.escribir(self.funciones[registro.nombre]["retorno"], valor)   # variable global
                siguiente = registro.regreso
            elif op == "ENDFUNC":
                registro = self.pila_ejecucion.pop()
                siguiente = registro.regreso
            elif op == "END":
                return False
            else:
                raise ErrorEjecucion(f"Operación desconocida: {op}")

            self.ip = siguiente
            return True


def ejecutar_obj(ruta_obj: str) -> None:
    with open(ruta_obj, encoding="utf-8") as f:
        MaquinaVirtual(json.load(f)).ejecutar()