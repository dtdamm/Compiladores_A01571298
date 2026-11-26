import ply.yacc as yacc
from scanner import tokens, lexer
from semantics import SemanticError, FunctionDirectory, get_result_type
from quadruples import QuadrupleGenerator

func_dir = None # Directorio de funciones
gen = None # Generador de cuádruplos

def generar_cuadruplo():
    der, tipo_der = gen.pop_operand()
    izq, tipo_izq = gen.pop_operand()
    op = gen.pop_operator()
    tipo_res = get_result_type(tipo_izq, tipo_der, op)
    temp = gen.new_temp()
    gen.add_quad(op, izq, der, temp)
    gen.push_operand(temp, tipo_res)

def checar_mulop():
    """Si el tope de POper es * o /, sus dos operandos ya están listos: genera."""
    if gen.top_operator() in ('*', '/'):
        generar_cuadruplo()

def p_Program(p) :
    '''Program  : PROGRAM ID SEMICOLON vars funcs MAIN Body END '''

def p_vars(p) :
    '''vars  : VAR vars_def
            | empty'''

def p_vars_def(p) :
    '''vars_def  : vars_def_body more_vars_def'''

def p_vars_def_body(p) :
    '''vars_def_body  : ID more_vars COLON TYPE SEMICOLON'''
    nombres = [p[1]] + p[2]
    try:
        for nombre in nombres:
            func_dir.add_variable(nombre, p[4])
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
    func_dir.reset_scope()

def p_func_def(p) :
    '''func_def  : tipo_func ID'''
    try:
        func_dir.add_function(p[2], p[1])
        func_dir.set_scope(p[2])
    except SemanticError as e:
        e.lineno = p.lineno(2)
        raise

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
        func_dir.add_param(func_dir.current_scope, p[1], p[3])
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
    gen.add_quad('=', res, None, p[1])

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
    '''F_call : ID LPAREN ope_expresion RPAREN'''
    try:
        func_dir.get_function(p[1])
    except SemanticError as e:
        e.lineno = p.lineno(1)
        raise

def p_ope_expresion(p) :
    '''ope_expresion : EXPRESION more_ope_expresion
                    | empty'''

def p_more_ope_expresion(p) :
    '''more_ope_expresion : COMMA EXPRESION more_ope_expresion
                        | empty'''

def p_Print(p) :
    '''Print : PRINT LPAREN expr_o_str opc_expr_o_str RPAREN SEMICOLON'''

def p_expr_o_str_expr(p) :
    '''expr_o_str : EXPRESION'''
    # Corre cada vez que termina una expresión dentro del print;
    # su resultado está en el tope de PilaO
    res, _ = gen.pop_operand()      # el tipo no importa: int y float se imprimen igual

    # Un cuádruplo print por cada elemento, en orden
    gen.add_quad('print', None, None, res)


def p_expr_o_str_str(p) :
    '''expr_o_str : CTE_STRING'''
    # Un string no forma parte de ninguna expresión, así que no toca las pilas.
    # p[1] es el texto sin comillas (el scanner se las quita);
    # se le vuelven a poner para que en la tabla no parezca una variable
    gen.add_quad('print', None, None, f'"{p[1]}"')

def p_opc_expr_o_str(p) :
    '''opc_expr_o_str : COMMA expr_o_str opc_expr_o_str
                    | empty'''

def p_Read(p) :
    '''Read : READ LPAREN ID RPAREN SEMICOLON'''
    try:
        func_dir.lookup_variable(p[3])
    except SemanticError as e:
        e.lineno = p.lineno(3) 
        raise

    # Genera el cuádruplo: "lee un valor y guárdalo en la variable".
    # No usa las pilas porque no hay expresión
    gen.add_quad('read', None, None, p[3])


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
    # var_cte ya metió su operando; p[1] es el signo
    if p[1] == '-':
        valor, tipo = gen.pop_operand()
        if isinstance(valor, (int, float)):
            gen.push_operand(-valor, tipo)          # constante: se niega directo
        else:
            temp = gen.new_temp()
            gen.add_quad('*', -1, valor, temp)      # variable: -A = -1 * A
            gen.push_operand(temp, tipo)
    checar_mulop()

def p_FACTOR_var(p):
    '''FACTOR : var_cte'''
    checar_mulop()

def p_FACTOR_call(p):
    '''FACTOR : F_call'''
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
    gen.push_operand(p[1], var["type"])

def p_var_cte_cte(p) :
    '''var_cte : CTE'''
    valor, tipo = p[1]
    gen.push_operand(valor, tipo)
    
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
    # La expresión ya se tradujo; su resultado está en el tope de PilaO
    res, _ = gen.pop_operand()

    # Por ahora solo marca qué valor se regresa.
    gen.add_quad('return', None, None, res)

def p_empty(p):
    '''empty :'''

def p_error(p):
    if p:
        raise SyntaxError(f"Sintacticamente no bailamos las calmadas por culpa de '{p.value}' ({p.type}) en {p.lineno}")
    raise SyntaxError("Se acabo la fiesta y ni pusieron las calmadas")

parser = yacc.yacc(debug=True)

def parse(codigo):
    global func_dir
    global gen
    gen = QuadrupleGenerator()                 
    func_dir = FunctionDirectory()
    lexer.lineno = 1
    parser.parse(codigo, lexer=lexer)
    return gen