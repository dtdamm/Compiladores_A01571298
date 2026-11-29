# Compilador y Máquina Virtual para Baby Duck

Diego Torre Damm · A01571298

Compilador del lenguaje Baby Duck escrito en Python con PLY. Traduce un programa a cuádruplos
con direcciones virtuales, genera un código objeto (JSON) y lo ejecuta en una máquina virtual.

## Requisitos

- Python 3.12
- Las dependencias de `requirements.txt` (PLY y pytest)

```bash
python -m venv .venv
source .venv/bin/activate          # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Probar tu propio programa

1. Escribe tu programa en un archivo con extensión `.bduck`, por ejemplo `mi_programa.bduck`:

   ```
   program Hola;
   var A: int;
   main {
       A = 2 + 3 * 4;
       print("Resultado:", A);
   }
   end
   ```

2. Desde la carpeta raíz del proyecto, ejecútalo:

   ```bash
   python main.py mi_programa.bduck
   ```

   Se imprime la salida del programa y se genera `mi_programa.obj.json` con el código objeto.

3. Para ver todo lo que pasa por dentro (tokens, tablas, cuádruplos, código objeto y ejecución paso a paso):

   ```bash
   python traza.py mi_programa.bduck
   python traza.py mi_programa.bduck --paso                  # pausa en cada cuádruplo
   python traza.py mi_programa.bduck --sin-color > traza.txt # guardar en un archivo
   ```

Si tu programa usa `read`, escribe el valor en la terminal y presiona Enter, o pásalo desde el comando:

```bash
echo 5 | python main.py mi_programa.bduck
```

## Reglas básicas del lenguaje

- Los identificadores empiezan con mayúscula (`A`, `Total`); las palabras reservadas van en minúsculas.
- Los comentarios empiezan con `merm` y terminan al final de la línea.
- `if` y `while` terminan con su propio `;`: `if (A > 0) [ print(A); ];`
- Tipos: `int` y `float`. La división siempre da `float`, y `int = float` es error.

## Correr los tests

```bash
python -m pytest tests/ -v
```

| Carpeta | Qué verifica |
|---|---|
| `tests/casos/validos/` | Programas que deben compilar sin errores |
| `tests/casos/error_lexico/` | Deben lanzar un error léxico |
| `tests/casos/error_sintactico/` | Deben lanzar un error sintáctico |
| `tests/casos/error_semantico/` | Deben lanzar un error semántico |
| `tests/casos/cuadruplos/` | Los cuádruplos generados deben ser los esperados |
| `tests/casos/ejecucion/` | Lo que imprime la máquina virtual debe coincidir con la salida esperada |

Para agregar un caso, crea un archivo en la carpeta que corresponda; pytest los recorre todos.
En `cuadruplos/`, los cuádruplos esperados se escriben como comentarios, uno por línea y en orden:

```
merm cuad: ("+", "A", "B", "t1")
```

## Estructura

| Archivo | Función |
|---|---|
| `compilador/` | Scanner, parser, semántica, cuádruplos y memoria virtual |
| `obj.py` | Arma y escribe el código objeto |
| `virt_machine.py` | Máquina virtual y memoria de ejecución |
| `main.py` | Compila y ejecuta un programa |
| `traza.py` | Prueba de escritorio de todas las etapas |
| `tests/` | Pruebas con pytest |