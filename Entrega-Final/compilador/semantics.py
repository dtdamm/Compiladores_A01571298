"""Estructuras semánticas del compilador: errores, directorio de funciones, tablas de variables y cubo semántico."""


GLOBAL_SCOPE = "global"

# Cubo semántico: (tipo_izq, tipo_der, operador) -> tipo_resultado
# Los relacionales regresan int (0 = falso, 1 = verdadero), ya que no hay bool.
SEMANTIC_CUBE: dict = {
    # Suma
    ("int", "int", "+"): "int",
    ("int", "float", "+"): "float",
    ("float", "int", "+"): "float",
    ("float", "float", "+"): "float",
    # Resta
    ("int", "int", "-"): "int",
    ("int", "float", "-"): "float",
    ("float", "int", "-"): "float",
    ("float", "float", "-"): "float",
    # Multiplicación
    ("int", "int", "*"): "int",
    ("int", "float", "*"): "float",
    ("float", "int", "*"): "float",
    ("float", "float", "*"): "float",
    # División
    ("int", "int", "/"): "float",
    ("int", "float", "/"): "float",
    ("float", "int", "/"): "float",
    ("float", "float", "/"): "float",
    # Mayor que
    ("int", "int", ">"): "int",
    ("int", "float", ">"): "int",
    ("float", "int", ">"): "int",
    ("float", "float", ">"): "int",
    # Menor que
    ("int", "int", "<"): "int",
    ("int", "float", "<"): "int",
    ("float", "int", "<"): "int",
    ("float", "float", "<"): "int",
    # Diferente
    ("int", "int", "!="): "int",
    ("int", "float", "!="): "int",
    ("float", "int", "!="): "int",
    ("float", "float", "!="): "int",
    # Asignación
    ("int", "int", "="): "int",
    ("float", "int", "="): "float",
    ("float", "float", "="): "float",
}


class SemanticError(Exception):
    """Error semántico detectado durante el análisis del programa.""" 

    def __init__(self, message: str, lineno: int | None = None):
        """Crea el error con su mensaje y, opcionalmente, la línea donde ocurrió."""
        super().__init__(message)
        self.message: str = message
        self.lineno: int | None = lineno

    def __str__(self) -> str:
        """Devuelve el mensaje formateado del error."""
        if self.lineno is not None:
            return f"Error semántico en la línea {self.lineno}: {self.message}"
        return f"Error semántico: {self.message}"


class VariableTable:
    """Tabla de variables de un scope: nombre -> información de la variable."""

    def __init__(self, scope_name: str):
        """Inicializa la tabla vacía asociada a un scope."""
        self.scope_name: str = scope_name
        self.variables: dict = {}

    def add(self, name: str, var_type: str, address: int) -> None:
        """Agrega una variable al scope con su dirección virtual, lanza SemanticError si ya existe."""
        if self.exists(name):
            raise SemanticError(f"Variable '{name}' ya declarada en el scope '{self.scope_name}'.")
        self.variables[name] = {"name": name, "type": var_type, "address": address}

    def exists(self, name: str) -> bool:
        """Indica si la variable está declarada en este scope."""
        if name in self.variables:
            return True
        return False

    def get(self, name: str) -> dict | None:
        """Regresa la información de la variable o None si no existe en este scope."""
        return self.variables.get(name, None)


class FunctionDirectory:
    """Directorio de funciones: nombre -> tipo de retorno, tipos de parámetros y tabla de variables."""

    def __init__(self):
        """Inicializa el directorio con el scope global como scope actual."""
        self.functions: dict = {}
        self.global_table: VariableTable = VariableTable(GLOBAL_SCOPE)
        self.current_scope: str = GLOBAL_SCOPE
        self.main_resources: dict | None = None

    # ---------- Funciones ----------

    def add_function(self, name: str, return_type: str) -> None:
        """Registra una función nueva con su tabla de variables, lanza SemanticError si ya existe."""
        if name in self.functions:
            raise SemanticError(f"Función '{name}' ya declarada.")
        self.functions[name] = {
            "return_type": return_type,
            "param_types": [],
            "variable_table": VariableTable(name),
            "start_quad": None,     # número del cuádruplo donde empieza el cuerpo de la función
            "has_return": False,    # si se encontró al menos un return dentro de la función
            "param_addresses": [],  # dirección de cada parámetro, en orden (para PARAM)
            "resources": None,      # cuántas locales y temporales usa (tamaño del ERA)
        }

    def function_exists(self, name: str) -> bool:
        """Indica si la función está declarada en el directorio."""
        if name in self.functions:
            return True
        return False

    def get_function(self, name: str) -> dict:
        """Regresa la entrada de la función, lanza SemanticError si no existe."""
        if name not in self.functions:
            raise SemanticError(f"Función '{name}' no declarada.")
        return self.functions[name]

    def add_param(self, func_name: str, param_name: str, param_type: str, address: int) -> None:
        """Agrega un parámetro a la tabla local y su tipo y dirección a las listas ordenadas."""
        self.get_function(func_name)
        self.functions[func_name]["variable_table"].add(param_name, param_type, address)
        self.functions[func_name]["param_types"].append(param_type)
        self.functions[func_name]["param_addresses"].append(address)

    def get_param_types(self, func_name: str) -> list:
        """Regresa la lista ordenada de tipos de parámetros de la función."""
        return self.get_function(func_name)["param_types"]

    # ---------- Scope ----------

    def set_scope(self, scope_name: str) -> None:
        """Cambia el scope actual a la función indicada."""
        if scope_name not in self.functions:
            raise SemanticError(f"Scope '{scope_name}' no existe.")
        self.current_scope = scope_name

    def reset_scope(self) -> None:
        """Regresa el scope actual al global."""
        self.current_scope = GLOBAL_SCOPE

    def get_current_table(self) -> VariableTable:
        """Regresa la tabla de variables del scope actual."""
        if self.current_scope == GLOBAL_SCOPE:
            return self.global_table
        return self.functions[self.current_scope]["variable_table"]

    # ---------- Variables ----------
    def add_variable(self, name: str, var_type: str, address: int) -> None:
            """Declara una variable con su dirección en el scope actual."""
            self.get_current_table().add(name, var_type, address)
            
    def lookup_variable(self, name: str) -> dict:
        """Busca la variable en el scope local y luego en el global, lanza SemanticError si no existe."""
        if self.current_scope != GLOBAL_SCOPE:
            local_table = self.get_current_table()
            if local_table.exists(name):
                return local_table.get(name)
        if self.global_table.exists(name):
            return self.global_table.get(name)
        raise SemanticError(f"Variable '{name}' no declarada en el scope '{self.current_scope}' ni en el global.")


def get_result_type(left_type: str, right_type: str, operator: str) -> str:
    """Consulta el cubo semántico, lanza SemanticError si la operación no es válida."""
    result_type = SEMANTIC_CUBE.get((left_type, right_type, operator))
    if result_type is None:
        raise SemanticError(f"Operación inválida: {left_type} {operator} {right_type}.")
    return result_type
