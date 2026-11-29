import ply.yacc as yacc
from compilador.scanner import tokens, lexer
from compilador.semantics import SemanticError, FunctionDirectory, get_result_type, GLOBAL_SCOPE
from compilador.quadruples import QuadrupleGenerator
from compilador.virt_memory import VirtualMemory

func_dir = None # Directorio de funciones
gen = None # Generador de cuádruplos
mem = None # Memoria virtual

# ════════════════════════════════════════════════════════════════════════════
# Helper de generación (lo usan los puntos 6, 7 y 8)
# ════════════════════════════════════════════════════════════════════════════
def generar_cuadruplo():
    der, tipo_der = gen.pop_operand()
    izq, tipo_izq = gen.pop_operand()
    op = gen.pop_operator()
    tipo_res = get_result_type(tipo_izq, tipo_der, op)
    temp = gen.new_temp(tipo_res)      # dirección temporal del tipo que dio el cubo
    gen.add_quad(op, izq, der, temp)
    gen.push_operand(temp, tipo_res)



# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 18c · Programa, después de end
# Guarda los recursos de main y genera (END, _, _, _)
# ════════════════════════════════════════════════════════════════════════════
# el programa completo, con encabezado, variables, funciones, main y end.
def p_Program(p) :
    '''Program  : PROGRAM ID SEMICOLON np_goto_main vars funcs MAIN np_main Body END'''
    # Temporales que usó main
    func_dir.main_resources = mem.cerrar_funcion()
    # Marca el fin de la ejecución
    gen.add_quad('END', None, None, None)

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 18a · Programa, después de ;
# Genera (GOTO, _, _, ?) hacia main y mete su índice a PSaltos
# ════════════════════════════════════════════════════════════════════════════
# marcador vacío después del encabezado 'program Nombre;'.
def p_np_goto_main(p):
    '''np_goto_main :'''
    # Corre antes de las variables y funciones. El primer cuádruplo del programa
    # debe saltarse el código de las funciones e ir directo a main.
    # Todavía no sabemos dónde empieza main, así que el destino queda vacío.
    indice = gen.add_quad('GOTO', None, None, None)
    gen.push_salto(indice)

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 6 · TÉRMINO, después de cada FACTOR
# ════════════════════════════════════════════════════════════════════════════

def checar_mulop():
    """Si el tope de POper es * o /, sus dos operandos ya están listos: genera."""
    if gen.top_operator() in ('*', '/'):
        generar_cuadruplo()

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 18b · Programa, después de main
# Rellena el GOTO del inicio con el cuádruplo donde empieza main
# ════════════════════════════════════════════════════════════════════════════
# marcador vacío justo después de 'main'.
def p_np_main(p):
    '''np_main :'''
    # Corre justo después de leer 'main'. Aquí empieza main, así que el GOTO
    # del inicio salta a este punto.
    gen.fill_quad(gen.pop_salto(), gen.next_quad())

# sección opcional de variables ('var' y sus declaraciones).
def p_vars(p) :
    '''vars  : VAR vars_def
            | empty'''


# una o más declaraciones ('A, B : int;') dentro de la sección var.
def p_vars_def(p) :
    '''vars_def  : vars_def_body more_vars_def'''

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 20 · VARS, después de ;
# Asigna una dirección global o local, según el scope, a cada variable declarada
# Punto semántico S2 · Variable doblemente declarada
# ════════════════════════════════════════════════════════════════════════════
# un grupo de declaraciones como 'A, B : tipo;'.
def p_vars_def_body(p) :
    '''vars_def_body  : ID more_vars COLON TYPE SEMICOLON'''
    primer_nombre = p[1]
    otros_nombres = p[2]          # lista que arma p_more_vars
    tipo = p[4]                   # 'int' o 'float', de p_TYPE
    linea = p.lineno(1)
    nombres = [primer_nombre] + otros_nombres
    # Las variables de main son globales y las de una función son locales
    segmento = "global" if func_dir.current_scope == GLOBAL_SCOPE else "local"
    try:
        for nombre in nombres:
            direccion = mem.asignar(segmento, tipo, nombre)
            func_dir.add_variable(nombre, tipo, direccion)
    except SemanticError as e:
        e.lineno = linea
        raise
    

# junta en una lista los nombres extra de un grupo (', B, C').
def p_more_vars(p) :
    '''more_vars  : COMMA ID more_vars
                | empty'''
    if len(p) == 4:               # COMMA ID more_vars
        nombre = p[2]
        resto = p[3]              # lista con los nombres que siguen
        p[0] = [nombre] + resto
    else:                         # empty
        p[0] = []



# más grupos de declaraciones después del primero, o fin.
def p_more_vars_def(p) :
    '''more_vars_def  : vars_def
                    | empty'''
    if len(p) == 4:
        p[0] = [p[2]] + p[3]
    else:
        p[0] = []


# tipo de dato (int o float); pasa el texto a la regla de arriba.
def p_TYPE(p) :
    '''TYPE  : INT 
            | FLOAT
    '''
    tipo = p[1]                   # el texto del token: 'int' o 'float'
    p[0] = tipo


# cero o más funciones, una tras otra, antes de main.
def p_funcs(p) :
    '''funcs  : FUNCTIONS funcs
            | empty'''

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 19c · FUNCS, al final
# Valida que una función con tipo tenga return, guarda sus recursos (tamaño del
# ERA) y genera (ENDFUNC, _, _, _)
# Punto semántico S5 · Regresa al scope global
# ════════════════════════════════════════════════════════════════════════════
# declaración completa de una función, con encabezado, parámetros, variables locales y cuerpo.
def p_FUNCTIONS(p) :
    '''FUNCTIONS  : func_def LPAREN params RPAREN LBRACKET vars Body RBRACKET SEMICOLON'''
    linea = p.lineno(2)           # línea del '(' de la función
    func = func_dir.get_function(func_dir.current_scope)
    # Por regla de clase, una función con tipo debe tener al menos un return
    if func["return_type"] != 'void' and not func["has_return"]:
        raise SemanticError(
            f"La función '{func_dir.current_scope}' es {func['return_type']} y no tiene return.",
            linea)
    func["resources"] = mem.cerrar_funcion()
    # Fin de la función. En ejecución, aquí se regresa a quien la llamó
    gen.add_quad('ENDFUNC', None, None, None)
    func_dir.reset_scope()

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 19a · FUNCS, después de id
# Registra la función, crea su variable global de retorno si no es void y guarda
# su cuádruplo de inicio
# Punto semántico S3 · Función doblemente declarada
# ════════════════════════════════════════════════════════════════════════════
# encabezado de una función (tipo y nombre).
def p_func_def(p) :
    '''func_def  : tipo_func ID'''
    tipo_retorno = p[1]           # 'void', 'int' o 'float', de p_tipo_func
    nombre = p[2]
    linea = p.lineno(2)
    try:
        func_dir.add_function(nombre, tipo_retorno)
        # Por convención de clase, si la función regresa un valor se crea una
        # variable global con su nombre y su tipo, donde se guarda el valor de retorno
        if tipo_retorno != 'void':
            direccion = mem.asignar("global", tipo_retorno, nombre)
            func_dir.global_table.add(nombre, tipo_retorno, direccion)
        func_dir.set_scope(nombre)
    except SemanticError as e:
        e.lineno = linea
        raise
    # Los parámetros y las variables locales no generan cuádruplos, así que
    # el siguiente cuádruplo que se genere será el primero del cuerpo
    func_dir.get_function(nombre)["start_quad"] = gen.next_quad()

# tipo de una función (void o TYPE); lo pasa a p_func_def.
def p_tipo_func(p) :
    '''tipo_func  : VOID 
                    | TYPE'''
    tipo = p[1]                   # 'void' o el tipo que regresó p_TYPE
    p[0] = tipo


# lista opcional de parámetros de una función.
def p_params(p) :
    '''params  : def_ids
            | empty'''

# un parámetro seguido, opcionalmente, de más parámetros.
def p_def_ids(p) :
    '''def_ids  : param more_def_ids'''

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 19b · FUNCS, después de cada parámetro
# Asigna una dirección local al parámetro y la guarda en orden
# Punto semántico S4 · Parámetro duplicado
# ════════════════════════════════════════════════════════════════════════════
# un parámetro de la forma 'Nombre : tipo'.
def p_param(p) :
    '''param : ID COLON TYPE'''
    nombre = p[1]
    tipo = p[3]
    linea = p.lineno(1)
    try:
        direccion = mem.asignar("local", tipo, nombre)   # los parámetros son locales
        func_dir.add_param(func_dir.current_scope, nombre, tipo, direccion)
    except SemanticError as e:
        e.lineno = linea
        raise

# coma y más parámetros, o fin de la lista.
def p_more_def_ids(p) :
    '''more_def_ids  : COMMA def_ids
                    | empty'''

# cuerpo de main o de una función, entre '{' y '}'.
def p_Body(p) :
    '''Body  : LBRACE state_opc RBRACE'''

# cero o más estatutos, uno tras otro.
def p_state_opc(p) :
    '''state_opc  : statement state_opc
                | empty'''

# un estatuto simple (state) o un bloque entre corchetes (B_state).
def p_statement(p) :
    '''statement  : state 
                    | B_state'''


# bloque '[' estatutos ']' que agrupa varios estatutos donde se espera uno.
def p_B_state(p):
    '''B_state : LBRACKET state_opc RBRACKET'''


# alternativas de estatuto; una llamada como estatuto lleva su propio ';' y su valor se descarta.
def p_state(p):
    '''state : ASSIGNATION 
            | CONDITION 
            | CYCLE 
            | F_call SEMICOLON 
            | Print 
            | Read 
            | Return'''

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 12 · ASSIGN, después de EXPRESIÓN
# Saca el resultado, valida el tipo con el cubo (int = float es error) y genera
# (=, resultado, _, variable)
# Punto semántico S6 · Variable no declarada
# ════════════════════════════════════════════════════════════════════════════
# asignación de la forma 'X = expresión;'.
def p_ASSIGNATION(p) :
    '''ASSIGNATION : ID ASSIGN EXPRESION SEMICOLON'''
    nombre_var = p[1]
    linea = p.lineno(1)
    try:
        var = func_dir.lookup_variable(nombre_var)    # S6: variable no declarada
        res, tipo_res = gen.pop_operand()             # resultado de la expresión
        get_result_type(var["type"], tipo_res, '=')   # int = float lanza error
    except SemanticError as e:
        e.lineno = linea
        raise
    gen.add_quad('=', res, None, var["address"])

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 16c · CONDITION, al final de la regla
# Saca el salto pendiente de PSaltos y lo rellena con el número del cuádruplo actual
# ════════════════════════════════════════════════════════════════════════════
# estatuto if, con else opcional y su ';' final.
def p_CONDITION(p) :
    '''CONDITION : IF LPAREN EXPRESION RPAREN np_gotof statement else SEMICOLON'''
    # Al terminar el if se rellena el salto pendiente: el GOTOF si no hubo else,
    # o el GOTO si lo hubo
    pendiente = gen.pop_salto()
    gen.fill_quad(pendiente, gen.next_quad())

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 16 · CONDITION y CYCLE, después de )
# Saca el resultado de la condición (0 es falso), genera (GOTOF, cond, _, ?) y mete
# su índice a PSaltos
# ════════════════════════════════════════════════════════════════════════════
# marcador vacío después del ')' de la condición de un if o un while.
def p_np_gotof(p):
    '''np_gotof :'''
    # Corre justo después de ')', cuando la condición ya se tradujo
    cond, _ = gen.pop_operand()             # resultado de la condición (0 o distinto de 0)
    indice = gen.add_quad('GOTOF', cond, None, None)   # destino vacío por ahora
    gen.push_salto(indice)                  # se rellena cuando se sepa a dónde saltar


# parte opcional 'else estatuto' de un if.
def p_else(p) :
    '''else : ELSE np_else statement
            | empty'''


# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 16a · CONDITION, después de else
# Genera (GOTO, _, _, ?), rellena el GOTOF pendiente con el cuádruplo actual y mete
# la posición del GOTO a PSaltos
# ════════════════════════════════════════════════════════════════════════════
# marcador vacío justo después de 'else'.
def p_np_else(p):
    '''np_else :'''
    # Corre justo después de 'else'. Al terminar el cuerpo verdadero
    # hay que saltarse el cuerpo falso
    goto = gen.add_quad('GOTO', None, None, None)   # destino vacío por ahora
    # El GOTOF del if debe brincar al inicio del else (lo que sigue a este GOTO)
    gotof = gen.pop_salto()
    gen.fill_quad(gotof, gen.next_quad())
    # Ahora el pendiente es el GOTO, que se rellena al terminar el if
    gen.push_salto(goto)

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 16d · CYCLE, al final del estatuto
# Saca el GOTOF y el punto de regreso de PSaltos, genera (GOTO, _, _, regreso) y
# rellena el GOTOF con el índice actual
# ════════════════════════════════════════════════════════════════════════════
# estatuto while de la forma 'while (expresión) do estatuto ;'.
def p_CYCLE(p) :
    '''CYCLE : WHILE np_while LPAREN EXPRESION RPAREN np_gotof DO statement SEMICOLON'''
    # Al terminar el cuerpo del ciclo
    fin = gen.pop_salto()                   # el GOTOF de la condición
    retorno = gen.pop_salto()               # dónde empieza la condición
    gen.add_quad('GOTO', None, None, retorno)       # regresa a evaluar la condición
    gen.fill_quad(fin, gen.next_quad())     # si es falsa, sale después del GOTO


# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 16b · CYCLE, antes de la condición
# Guarda el índice del cuádruplo actual en PSaltos como punto de regreso del ciclo
# ════════════════════════════════════════════════════════════════════════════
# marcador vacío justo después de 'while', antes de la condición.
def p_np_while(p):
    '''np_while :'''
    # Corre justo después de 'while', antes de traducir la condición, y
    # guarda dónde empieza para poder regresar ahí
    gen.push_salto(gen.next_quad())

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 17c · F_Call, después de )
# Valida el número de argumentos, quita el fondo falso y genera
# (GOSUB, función, _, cuádruplo de inicio)
# ════════════════════════════════════════════════════════════════════════════
# llamada a función, con su nombre y sus argumentos entre paréntesis.
def p_F_call(p) :
    '''F_call : call_id LPAREN ope_expresion RPAREN'''
    # Ya se tradujeron todos los argumentos
    llamada = gen.PLlamadas.pop()
    esperados = len(llamada["func"]["param_types"])
    # Faltaron argumentos (los de más se detectan en p_arg)
    if llamada["k"] != esperados:
        raise SemanticError(
            f"La función '{llamada['nombre']}' espera {esperados} argumentos y recibió {llamada['k']}.",
            llamada["linea"])
    gen.pop_fondo_falso()   # los argumentos ya no necesitan estar aislados
    # Salta al inicio de la función guardando a dónde regresar
    gen.add_quad('GOSUB', llamada["nombre"], None, llamada["func"]["start_quad"])
    # Pasa nombre, tipo y línea a quien use la llamada (FACTOR o estatuto)
    p[0] = (llamada["nombre"], llamada["func"]["return_type"], llamada["linea"])


# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 17a · F_Call, después de id
# Valida que la función exista, genera (ERA, _, _, función), registra la llamada en
# PLlamadas y mete un fondo falso
# Punto semántico S9 · Función no declarada
# ════════════════════════════════════════════════════════════════════════════
# nombre de la función en una llamada (un ID seguido de '(').
def p_call_id(p) :
    '''call_id : ID'''
    # Corre en cuanto se sabe que el ID es una llamada (el siguiente token es '(')
    nombre_func = p[1]
    linea = p.lineno(1)
    try:
        func = func_dir.get_function(nombre_func)      # S9: función no declarada
    except SemanticError as e:
        e.lineno = linea
        raise
    # Aparta la memoria de la función antes de mandarle parámetros
    gen.add_quad('ERA', None, None, nombre_func)
    # Registra qué función se llama y en qué parámetro vamos (k)
    gen.PLlamadas.append({"nombre": nombre_func, "func": func, "k": 0, "linea": linea})
    # El fondo falso evita que los argumentos se mezclen con operadores de afuera
    gen.push_fondo_falso()


# lista opcional de argumentos de una llamada.
def p_ope_expresion(p) :
    '''ope_expresion : arg more_ope_expresion
                    | empty'''


# coma y más argumentos, o fin de la lista.
def p_more_ope_expresion(p) :
    '''more_ope_expresion : COMMA arg more_ope_expresion
                        | empty'''


# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 17b · F_Call, después de cada EXPRESIÓN
# Valida el tipo del argumento contra el parámetro y genera (PARAM, valor, _, k)
# ════════════════════════════════════════════════════════════════════════════
# un argumento de una llamada (una expresión).
def p_arg(p) :
    '''arg : EXPRESION'''
    # Corre en cuanto termina cada argumento, de izquierda a derecha
    llamada = gen.PLlamadas[-1]                 # la llamada en curso (la de más adentro)
    valor, tipo = gen.pop_operand()
    params = llamada["func"]["param_types"]
    k = llamada["k"]
    if k >= len(params):
        raise SemanticError(
            f"Demasiados argumentos en la llamada a '{llamada['nombre']}': espera {len(params)}.",
            llamada["linea"])
    # El argumento debe poder guardarse en el parámetro (mismo criterio que '=')
    try:
        get_result_type(params[k], tipo, '=')
    except SemanticError:
        raise SemanticError(
            f"Argumento {k + 1} de '{llamada['nombre']}': se esperaba {params[k]} y se recibió {tipo}.",
            llamada["linea"])
    gen.add_quad('PARAM', valor, None, k + 1)   # copia el argumento al parámetro k+1
    llamada["k"] = k + 1

# estatuto print; cada elemento genera su PRINT en p_expr_o_str_expr / p_expr_o_str_str.
def p_Print(p) :
    '''Print : PRINT LPAREN expr_o_str opc_expr_o_str RPAREN SEMICOLON'''

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 13 · Print, después de cada EXPRESIÓN o cte.string
# Genera (PRINT, _, _, valor) por cada elemento, en orden
# ════════════════════════════════════════════════════════════════════════════
# elemento del print que es una expresión.
def p_expr_o_str_expr(p) :
    '''expr_o_str : EXPRESION'''
    # Corre cada vez que termina una expresión dentro del print.
    # Su resultado está en el tope de PilaO
    res, _ = gen.pop_operand()      # el tipo no importa: int y float se imprimen igual

    # Un cuádruplo print por cada elemento, en orden
    gen.add_quad('PRINT', None, None, res)


# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 13 · Print, después de cada EXPRESIÓN o cte.string
# Genera (PRINT, _, _, valor), el string se registra en la tabla de constantes
# ════════════════════════════════════════════════════════════════════════════
# elemento del print que es un string.
def p_expr_o_str_str(p) :
    '''expr_o_str : CTE_STRING'''
    # Un string no forma parte de ninguna expresión, así que no toca las pilas.
    texto = p[1]                  # el texto sin comillas (el scanner se las quita)
    gen.add_quad('PRINT', None, None, mem.constante(texto, 'string'))

# coma y más elementos del print, o fin de la lista.
def p_opc_expr_o_str(p) :
    '''opc_expr_o_str : COMMA expr_o_str opc_expr_o_str
                    | empty'''

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 14 · Read, después de id
# Genera (READ, _, _, variable)
# Punto semántico S7 · Variable no declarada
# ════════════════════════════════════════════════════════════════════════════
# lectura de la forma 'read(X);'.
def p_Read(p) :
    '''Read : READ LPAREN ID RPAREN SEMICOLON'''
    nombre_var = p[3]
    linea = p.lineno(3)
    try:
        var = func_dir.lookup_variable(nombre_var)
    except SemanticError as e:
        e.lineno = linea
        raise
    gen.add_quad('READ', None, None, var["address"])


# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 8 · EXPRESIÓN, al final
# Si el tope de POper es relacional, genera el cuádruplo (resultado tipo int)
# ════════════════════════════════════════════════════════════════════════════
# una EXP, opcionalmente comparada con otra EXP.
def p_EXPRESION(p) :
    '''EXPRESION : EXP exp_final'''
    # Corre cuando ya se leyeron las dos EXP. Si hubo relop, genera la comparación
    if gen.top_operator() in ('>', '<', '!='):
        generar_cuadruplo()

# parte opcional 'relacional EXP' de una expresión (máximo un relacional).
def p_exp_final(p) :
    '''exp_final : relop EXP
                | empty'''

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 5 · EXPRESIÓN, después de >, < o !=
# ════════════════════════════════════════════════════════════════════════════
# operador relacional (>, < o !=).
def p_relop(p) :
    '''relop : GT 
            | LT 
            | NE'''
    operador = p[1]               # '>', '<' o '!='
    gen.push_operator(operador)

# suma o resta de términos (un TERMINO seguido de más términos).
def p_EXP(p) :
    '''EXP : TERMINO xtra_term'''

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 3 · EXP, después de + o -
# ════════════════════════════════════════════════════════════════════════════
# operador binario de suma o resta.
def p_addop(p):
    '''addop : PLUS
            | MINUS'''
    operador = p[1]               # '+' o '-'
    gen.push_operator(operador)

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 4 · TÉRMINO, después de * o /
# ════════════════════════════════════════════════════════════════════════════
# operador de multiplicación o división.
def p_mulop(p):
    '''mulop : MULT
            | DIV'''
    operador = p[1]               # '*' o '/'
    gen.push_operator(operador)
    
# más términos con + o -, o fin (la asociatividad izquierda la da p_TERMINO).
def p_xtra_term(p) :
    '''xtra_term : addop TERMINO xtra_term 
                | empty'''

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 7 · EXP, después de cada TÉRMINO
# Si el tope de POper es + o -, genera el cuádruplo de la misma forma
# ════════════════════════════════════════════════════════════════════════════
# un factor seguido de más factores con * o /.
def p_TERMINO(p) :
    '''TERMINO : FACTOR xtra_factor'''
    if gen.top_operator() in ('+', '-'):
        generar_cuadruplo()

# más factores con * o /, o fin (la generación la hace checar_mulop).
def p_xtra_factor(p) :
    '''xtra_factor : mulop FACTOR xtra_factor 
                    | empty'''

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 9 · FACTOR, después de (
# ════════════════════════════════════════════════════════════════════════════
# marcador vacío justo después de '(' en un factor.
def p_np_fondo(p):
    '''np_fondo :'''
    # Corre justo después de '(' para aislar lo de adentro
    gen.push_fondo_falso()

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 10 · FACTOR, después de )
# ════════════════════════════════════════════════════════════════════════════
# factor formado por una expresión entre paréntesis.
def p_FACTOR_paren(p):
    '''FACTOR : LPAREN np_fondo EXPRESION RPAREN'''
    gen.pop_fondo_falso()   # primero quitar el piso
    checar_mulop()          # para que el chequeo vea el operador de afuera

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 11 · FACTOR, después del signo - y de id/CTE
# ════════════════════════════════════════════════════════════════════════════
# factor con signo: '+' o '-' seguido de una variable o constante.
def p_FACTOR_unario(p):
    '''FACTOR : plus_minus var_cte'''
    signo = p[1]                  # '+' o '-', de p_plus_minus
    if signo == '-':
        direccion, tipo = gen.pop_operand()
        valor = mem.valor_de_constante(direccion)
        if valor is not None:
            # Si es constante, se niega directo y se usa la dirección de la constante negada
            gen.push_operand(mem.constante(-valor, tipo), tipo)
        else:
            # Si es variable, -A se calcula como -1 * A
            temp = gen.new_temp(tipo)
            gen.add_quad('*', mem.constante(-1, 'int'), direccion, temp)
            gen.push_operand(temp, tipo)
    checar_mulop()

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 6 · TÉRMINO, después de cada FACTOR (factor variable o constante)
# ════════════════════════════════════════════════════════════════════════════
# factor que es una variable o una constante.
def p_FACTOR_var(p):
    '''FACTOR : var_cte'''
    checar_mulop()

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 17d · FACTOR, después de F_Call
# ════════════════════════════════════════════════════════════════════════════
# factor que es una llamada a función.
def p_FACTOR_call(p):
    '''FACTOR : F_call'''
    nombre, tipo, linea = p[1]    # la tupla que arma p_F_call
    # Una función void no regresa nada que usar en una expresión
    if tipo == 'void':
        raise SemanticError(
            f"La función '{nombre}' es void y no puede usarse en una expresión.", linea)
    # Copia el valor de retorno (la variable global de la función) a un temporal,
    # para que la siguiente llamada a la misma función no lo sobrescriba
    direccion_func = func_dir.global_table.get(nombre)["address"]  # variable global de la función
    temp = gen.new_temp(tipo)
    gen.add_quad('=', direccion_func, None, temp)
    gen.push_operand(temp, tipo)
    checar_mulop()         

# signo unario + o -; lo pasa a p_FACTOR_unario.
def p_plus_minus(p) :
    '''plus_minus : PLUS 
            | MINUS'''
    signo = p[1]
    p[0] = signo                  # pasa '+' o '-' a FACTOR

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 1 · FACTOR, después de id
# Punto semántico S8 · Variable no declarada
# ════════════════════════════════════════════════════════════════════════════
# variable dentro de una expresión (un ID).
def p_var_cte_id(p) :
    '''var_cte : ID'''
    nombre_var = p[1]
    linea = p.lineno(1)
    try:
        var = func_dir.lookup_variable(nombre_var)
    except SemanticError as e:
        e.lineno = linea
        raise
    gen.push_operand(var["address"], var["type"])     # la dirección, no el nombre


# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 2 · FACTOR, después de CTE
# ════════════════════════════════════════════════════════════════════════════
# constante dentro de una expresión.
def p_var_cte_cte(p) :
    '''var_cte : CTE'''
    valor, tipo = p[1]            # la tupla que arma p_CTE
    gen.push_operand(mem.constante(valor, tipo), tipo)  # dirección de la tabla de constantes
    
# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 2 · FACTOR, después de CTE (tipo de la constante)
# ════════════════════════════════════════════════════════════════════════════
# constante numérica, entera o flotante.
def p_CTE(p) :
    '''CTE : CTE_INT 
            | CTE_FLOAT'''
    valor = p[1]                  # el valor del token, que el scanner ya convirtió a int o float
    token = p.slice[1]            # el token completo; .type dice si fue CTE_INT o CTE_FLOAT
    tipo = "int" if token.type == "CTE_INT" else "float"
    # Por defecto CTE vale None; aquí pasa a valer una tupla como (5, "int")
    p[0] = (valor, tipo)

# ════════════════════════════════════════════════════════════════════════════
# Punto neurálgico 15 · Return, después de EXPRESIÓN
# ════════════════════════════════════════════════════════════════════════════
# estatuto return de la forma 'return expresión;'.
def p_Return(p) :
    '''Return : RETURN EXPRESION SEMICOLON'''
    linea = p.lineno(1)
    res, tipo_res = gen.pop_operand()
    scope = func_dir.current_scope
    try:
        # return fuera de una función (en main) no tiene a quién regresar
        if scope == GLOBAL_SCOPE:
            raise SemanticError("return solo puede usarse dentro de una función.")
        func = func_dir.get_function(scope)
        # una función void no regresa valores
        if func["return_type"] == 'void':
            raise SemanticError(f"La función '{scope}' es void y no puede regresar un valor.")
        # el valor debe poder guardarse en el tipo de la función (mismo criterio que '=')
        get_result_type(func["return_type"], tipo_res, '=')
    except SemanticError as e:
        e.lineno = linea
        raise
    func["has_return"] = True
    gen.add_quad('RETURN', None, None, res)


# producción vacía (ε) para las partes opcionales de la gramática.
def p_empty(p):
    '''empty :'''

# PLY la llama cuando ningún token puede seguir y lanza SyntaxError (sin token, el archivo terminó antes de tiempo).
def p_error(p):
    if p:
        raise SyntaxError(f"Sintacticamente no bailamos las calmadas por culpa de '{p.value}' ({p.type}) en {p.lineno}")
    raise SyntaxError("Se acabo la fiesta y ni pusieron las calmadas")

# Construye el parser LALR(1) a partir de todas las funciones p_ de este archivo
# (debug=True escribe parser.out con la tabla de estados y los conflictos)
parser = yacc.yacc(debug=True)

# ════════════════════════════════════════════════════════════════════════════
# Punto semántico S1 · parse()
# Instancia el directorio de funciones (y la memoria virtual y el generador de
# cuádruplos) al iniciar cada compilación
# ════════════════════════════════════════════════════════════════════════════
def parse(codigo):
    global func_dir, gen, mem
    mem = VirtualMemory()
    gen = QuadrupleGenerator(mem)
    func_dir = FunctionDirectory()
    lexer.lineno = 1
    parser.parse(codigo, lexer=lexer)
    return gen