import ply.yacc as yacc
from compilador.scanner import tokens, lexer
from compilador.semantics import SemanticError, FunctionDirectory, get_result_type, GLOBAL_SCOPE
from compilador.quadruples import QuadrupleGenerator
from compilador.virt_memory import VirtualMemory

func_dir = None # Directorio de funciones
gen = None # Generador de cuádruplos
mem = None # Memoria virtual

def generar_cuadruplo():
    der, tipo_der = gen.pop_operand()
    izq, tipo_izq = gen.pop_operand()
    op = gen.pop_operator()
    tipo_res = get_result_type(tipo_izq, tipo_der, op)
    temp = gen.new_temp(tipo_res)      # dirección temporal del tipo que dio el cubo
    gen.add_quad(op, izq, der, temp)
    gen.push_operand(temp, tipo_res)

def checar_mulop():
    """Si el tope de POper es * o /, sus dos operandos ya están listos: genera."""
    if gen.top_operator() in ('*', '/'):
        generar_cuadruplo()

def p_Program(p) :
    '''Program  : PROGRAM ID SEMICOLON np_goto_main vars funcs MAIN np_main Body END'''
    # Temporales que usó main
    func_dir.main_resources = mem.cerrar_funcion()
    # Al terminar todo el programa: marca el fin de la ejecución
    gen.add_quad('END', None, None, None)

def p_np_goto_main(p):
    '''np_goto_main :'''
    # Corre antes de las variables y funciones: el primer cuádruplo del programa
    # debe saltarse el código de las funciones e ir directo a main.
    # Todavía no sabemos dónde empieza main, así que el destino queda vacío.
    indice = gen.add_quad('GOTO', None, None, None)
    gen.push_salto(indice)


def p_np_main(p):
    '''np_main :'''
    # Corre justo después de leer 'main': aquí empieza main,
    # así que se rellena el GOTO del inicio con este punto.
    gen.fill_quad(gen.pop_salto(), gen.next_quad())
    
def p_vars(p) :
    '''vars  : VAR vars_def
            | empty'''

def p_vars_def(p) :
    '''vars_def  : vars_def_body more_vars_def'''

def p_vars_def_body(p) :
    '''vars_def_body  : ID more_vars COLON TYPE SEMICOLON'''
    nombres = [p[1]] + p[2]
    # Variables de main son globales; las de una función son locales
    segmento = "global" if func_dir.current_scope == GLOBAL_SCOPE else "local"
    try:
        for nombre in nombres:
            direccion = mem.asignar(segmento, p[4], nombre)
            func_dir.add_variable(nombre, p[4], direccion)
    except SemanticError as e:
        e.lineno = p.lineno(1)
        raise
    
def p_more_vars(p) :
    '''more_vars  : COMMA ID more_vars
                | empty'''
    if len(p) == 4:
        p[0] = [p[2]] + p[3]
    else:
        p[0] = []

def p_more_vars_def(p) :
    '''more_vars_def  : vars_def
                    | empty'''
    if len(p) == 4:
        p[0] = [p[2]] + p[3]
    else:
        p[0] = []

def p_TYPE(p) :
    '''TYPE  : INT 
            | FLOAT
    '''
    p[0] = p[1]

def p_funcs(p) :
    '''funcs  : FUNCTIONS funcs
            | empty'''

def p_FUNCTIONS(p) :
    '''FUNCTIONS  : func_def LPAREN params RPAREN LBRACKET vars Body RBRACKET SEMICOLON'''
    func = func_dir.get_function(func_dir.current_scope)
    # Regla de clase: una función con tipo debe tener al menos un return
    if func["return_type"] != 'void' and not func["has_return"]:
        raise SemanticError(
            f"La función '{func_dir.current_scope}' es {func['return_type']} y no tiene return.",
            p.lineno(2))    
    func["resources"] = mem.cerrar_funcion()
    # Marca el fin de la función: en ejecución, aquí se regresa a quien la llamó
    gen.add_quad('ENDFUNC', None, None, None)
    func_dir.reset_scope()

def p_func_def(p) :
    '''func_def  : tipo_func ID'''
    try:
        func_dir.add_function(p[2], p[1])
        # Convención de clase: si la función regresa un valor, se crea una
        # variable global con su nombre y su tipo; ahí se guarda el valor de retorno
        if p[1] != 'void':
            direccion = mem.asignar("global", p[1], p[2])
            func_dir.global_table.add(p[2], p[1], direccion)
        func_dir.set_scope(p[2])
    except SemanticError as e:
        e.lineno = p.lineno(2)
        raise
    # Los parámetros y las variables locales no generan cuádruplos, así que
    # el siguiente cuádruplo que se genere será el primero del cuerpo
    func_dir.get_function(p[2])["start_quad"] = gen.next_quad()

def p_tipo_func(p) :
    '''tipo_func  : VOID 
                    | TYPE'''
    p[0] = p[1]

def p_params(p) :
    '''params  : def_ids
            | empty'''

def p_def_ids(p) :
    '''def_ids  : param more_def_ids'''
    
def p_param(p) :
    '''param : ID COLON TYPE'''
    try:
        direccion = mem.asignar("local", p[3], p[1])   # los parámetros son locales
        func_dir.add_param(func_dir.current_scope, p[1], p[3], direccion)
    except SemanticError as e:
        e.lineno = p.lineno(1)
        raise

def p_more_def_ids(p) :
    '''more_def_ids  : COMMA def_ids
                    | empty'''

def p_Body(p) :
    '''Body  : LBRACE state_opc RBRACE'''

def p_state_opc(p) :
    '''state_opc  : statement state_opc
                | empty'''

def p_statement(p) :
    '''statement  : state 
                    | B_state'''

def p_B_state(p):
    '''B_state : LBRACKET state_opc RBRACKET'''

def p_state(p):
    '''state : ASSIGNATION 
            | CONDITION 
            | CYCLE 
            | F_call SEMICOLON 
            | Print 
            | Read 
            | Return'''

def p_ASSIGNATION(p) :
    '''ASSIGNATION : ID ASSIGN EXPRESION SEMICOLON'''
    try:
        var = func_dir.lookup_variable(p[1])          # S6: variable no declarada
        res, tipo_res = gen.pop_operand()             # resultado de la expresión
        get_result_type(var["type"], tipo_res, '=')   # int = float lanza error
    except SemanticError as e:
        e.lineno = p.lineno(1)
        raise
    gen.add_quad('=', res, None, var["address"])

def p_CONDITION(p) :
    '''CONDITION : IF LPAREN EXPRESION RPAREN np_gotof statement else SEMICOLON'''
    # Al terminar todo el if: el salto pendiente (el GOTOF si no hubo else,
    # o el GOTO si hubo else)
    pendiente = gen.pop_salto()
    gen.fill_quad(pendiente, gen.next_quad())

def p_np_gotof(p):
    '''np_gotof :'''
    # Corre justo después de ')': la condición ya se tradujo
    cond, _ = gen.pop_operand()             # resultado de la condición (0 o distinto de 0)
    indice = gen.add_quad('GOTOF', cond, None, None)   # destino vacío por ahora
    gen.push_salto(indice)                  # se rellena cuando se sepa a dónde saltar


def p_else(p) :
    '''else : ELSE np_else statement
            | empty'''


def p_np_else(p):
    '''np_else :'''
    # Corre justo después de 'else'. Al terminar el cuerpo verdadero
    # hay que saltarse el cuerpo falso:
    goto = gen.add_quad('GOTO', None, None, None)   # destino vacío por ahora
    # El GOTOF del if debe brincar al inicio del else (lo que sigue a este GOTO)
    gotof = gen.pop_salto()
    gen.fill_quad(gotof, gen.next_quad())
    # Ahora el pendiente es el GOTO: se rellena al terminar el if
    gen.push_salto(goto)

def p_CYCLE(p) :
    '''CYCLE : WHILE np_while LPAREN EXPRESION RPAREN np_gotof DO statement SEMICOLON'''
    # Al terminar el cuerpo:
    fin = gen.pop_salto()                   # el GOTOF de la condición
    retorno = gen.pop_salto()               # dónde empieza la condición
    gen.add_quad('GOTO', None, None, retorno)       # regresa a evaluar la condición
    gen.fill_quad(fin, gen.next_quad())     # si es falsa, sale después del GOTO


def p_np_while(p):
    '''np_while :'''
    # Corre justo después de 'while', antes de traducir la condición:
    # guarda dónde empieza la condición para poder regresar ahí
    gen.push_salto(gen.next_quad())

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


def p_call_id(p) :
    '''call_id : ID'''
    # Corre en cuanto se sabe que el ID es una llamada (el siguiente token es '(')
    try:
        func = func_dir.get_function(p[1])      # S9: función no declarada
    except SemanticError as e:
        e.lineno = p.lineno(1)
        raise
    # Aparta la memoria de la función antes de mandarle parámetros
    gen.add_quad('ERA', None, None, p[1])
    # Registra la llamada: qué función es y en qué parámetro vamos (k)
    gen.PLlamadas.append({"nombre": p[1], "func": func, "k": 0, "linea": p.lineno(1)})
    # Fondo falso: los argumentos no deben mezclarse con operadores de afuera
    gen.push_fondo_falso()


def p_ope_expresion(p) :
    '''ope_expresion : arg more_ope_expresion
                    | empty'''


def p_more_ope_expresion(p) :
    '''more_ope_expresion : COMMA arg more_ope_expresion
                        | empty'''


def p_arg(p) :
    '''arg : EXPRESION'''
    # Corre en cuanto termina CADA argumento, en orden de izquierda a derecha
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

def p_Print(p) :
    '''Print : PRINT LPAREN expr_o_str opc_expr_o_str RPAREN SEMICOLON'''

def p_expr_o_str_expr(p) :
    '''expr_o_str : EXPRESION'''
    # Corre cada vez que termina una expresión dentro del print;
    # su resultado está en el tope de PilaO
    res, _ = gen.pop_operand()      # el tipo no importa: int y float se imprimen igual

    # Un cuádruplo print por cada elemento, en orden
    gen.add_quad('PRINT', None, None, res)


def p_expr_o_str_str(p) :
    '''expr_o_str : CTE_STRING'''
    # Un string no forma parte de ninguna expresión, así que no toca las pilas.
    # p[1] es el texto sin comillas (el scanner se las quita);
    # se le vuelven a poner para que en la tabla no parezca una variable
    gen.add_quad('PRINT', None, None, mem.constante(p[1], 'string'))

def p_opc_expr_o_str(p) :
    '''opc_expr_o_str : COMMA expr_o_str opc_expr_o_str
                    | empty'''

def p_Read(p) :
    '''Read : READ LPAREN ID RPAREN SEMICOLON'''
    try:
        var = func_dir.lookup_variable(p[3])
    except SemanticError as e:
        e.lineno = p.lineno(3)
        raise
    gen.add_quad('READ', None, None, var["address"])


def p_EXPRESION(p) :
    '''EXPRESION : EXP exp_final'''
    # Corre cuando ya se leyeron las dos EXP; si hubo relop, genera la comparación
    if gen.top_operator() in ('>', '<', '!='):
        generar_cuadruplo()

def p_exp_final(p) :
    '''exp_final : relop EXP
                | empty'''

def p_relop(p) :
    '''relop : GT 
            | LT 
            | NE'''
    gen.push_operator(p[1])

def p_EXP(p) :
    '''EXP : TERMINO xtra_term'''

def p_addop(p):
    '''addop : PLUS
            | MINUS'''
    gen.push_operator(p[1])

def p_mulop(p):
    '''mulop : MULT
            | DIV'''
    gen.push_operator(p[1])
    
def p_xtra_term(p) :
    '''xtra_term : addop TERMINO xtra_term 
                | empty'''

def p_TERMINO(p) :
    '''TERMINO : FACTOR xtra_factor'''
    if gen.top_operator() in ('+', '-'):
        generar_cuadruplo()

def p_xtra_factor(p) :
    '''xtra_factor : mulop FACTOR xtra_factor 
                    | empty'''

def p_np_fondo(p):
    '''np_fondo :'''
    # Marcador: corre justo después de '(' para aislar lo de adentro
    gen.push_fondo_falso()

def p_FACTOR_paren(p):
    '''FACTOR : LPAREN np_fondo EXPRESION RPAREN'''
    gen.pop_fondo_falso()   # primero quitar el piso
    checar_mulop()          # para que el chequeo vea el operador de afuera

def p_FACTOR_unario(p):
    '''FACTOR : plus_minus var_cte'''
    if p[1] == '-':
        direccion, tipo = gen.pop_operand()
        valor = mem.valor_de_constante(direccion)
        if valor is not None:
            # Es constante: se niega directo y se usa la dirección de la constante negada
            gen.push_operand(mem.constante(-valor, tipo), tipo)
        else:
            # Es variable: -A = -1 * A
            temp = gen.new_temp(tipo)
            gen.add_quad('*', mem.constante(-1, 'int'), direccion, temp)
            gen.push_operand(temp, tipo)
    checar_mulop()

def p_FACTOR_var(p):
    '''FACTOR : var_cte'''
    checar_mulop()

def p_FACTOR_call(p):
    '''FACTOR : F_call'''
    nombre, tipo, linea = p[1]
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

def p_plus_minus(p) :
    '''plus_minus : PLUS 
            | MINUS'''
    p[0] = p[1]     # pasa '+' o '-' a FACTOR

def p_var_cte_id(p) :
    '''var_cte : ID'''
    try:
        var = func_dir.lookup_variable(p[1])
    except SemanticError as e:
        e.lineno = p.lineno(1)
        raise
    gen.push_operand(var["address"], var["type"])     # la dirección, no el nombre


def p_var_cte_cte(p) :
    '''var_cte : CTE'''
    valor, tipo = p[1]
    gen.push_operand(mem.constante(valor, tipo), tipo)  # dirección de la tabla de constantes
    
def p_CTE(p) :
    '''CTE : CTE_INT 
            | CTE_FLOAT'''
    # Aquí p[1] es el VALOR del token, que el scanner ya convirtió
    # p.slice[1] es el TOKEN completo; .type dice si fue CTE_INT o CTE_FLOAT
    tipo = "int" if p.slice[1].type == "CTE_INT" else "float"
    p[0] = (p[1], tipo)

    # Por defecto, CTE no vale nada (None).
    # Con esta línea CTE "vale" una tupla: (5, "int")
    p[0] = (p[1], tipo)

def p_Return(p) :
    '''Return : RETURN EXPRESION SEMICOLON'''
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
        e.lineno = p.lineno(1)
        raise
    func["has_return"] = True
    gen.add_quad('RETURN', None, None, res)


def p_empty(p):
    '''empty :'''

def p_error(p):
    if p:
        raise SyntaxError(f"Sintacticamente no bailamos las calmadas por culpa de '{p.value}' ({p.type}) en {p.lineno}")
    raise SyntaxError("Se acabo la fiesta y ni pusieron las calmadas")

parser = yacc.yacc(debug=True)

def parse(codigo):
    global func_dir, gen, mem
    mem = VirtualMemory()
    gen = QuadrupleGenerator(mem)
    func_dir = FunctionDirectory()
    lexer.lineno = 1
    parser.parse(codigo, lexer=lexer)
    return gen