import json  
from compilador import parser


def construir_obj(gen, func_dir) -> dict:
    mem = gen.memoria
    funciones = {}
    for nombre, f in func_dir.functions.items():
        retorno = None
        if f["return_type"] != "void":
            retorno = func_dir.global_table.get(nombre)["address"]
        funciones[nombre] = {
            "inicio": f["start_quad"],
            "recursos": f["resources"],
            "params": f["param_addresses"],
            "retorno": retorno,
        }

    return {
        "cuadruplos": [list(q.as_tuple()) for q in gen.quads],
        "constantes": [[direccion, valor] for (valor, _tipo), direccion in mem.constantes.items()],
        "globales": {
            "int": mem.contadores[("global", "int")],
            "float": mem.contadores[("global", "float")],
        },
        "main": func_dir.main_resources,
        "funciones": funciones,
    }


def compilar(ruta_fuente: str, ruta_obj: str) -> dict:
    with open(ruta_fuente, encoding="utf-8") as f:
        gen = parser.parse(f.read())
    obj = construir_obj(gen, parser.func_dir)
    with open(ruta_obj, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
    return obj