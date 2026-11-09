import ply.yacc as yacc
from scanner import tokens, lexer
from semantics import SemanticError, FunctionDirectory

func_dir = None 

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
        func_dir.lookup_variable(p[1])
    except SemanticError as e:
        e.lineno = p.lineno(1)
        raise

def p_CONDITION(p) :
    '''CONDITION : IF LPAREN EXPRESION RPAREN statement else SEMICOLON'''

def p_else(p) :
    '''else : ELSE statement
            | empty'''

def p_CYCLE(p) :
    '''CYCLE : WHILE LPAREN EXPRESION RPAREN DO statement SEMICOLON'''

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

def p_expr_o_str(p) :
    '''expr_o_str : EXPRESION 
                    | CTE_STRING'''

def p_opc_expr_o_str(p) :
    '''opc_expr_o_str : COMMA expr_o_str opc_expr_o_str
                    | empty'''

def p_Read(p) :
    '''Read : READ LPAREN ID RPAREN SEMICOLON'''
    try:
        func_dir.lookup_variable(p[3])
    except SemanticError as e:
        e.lineno = p.lineno(3)   # el ID está en la posición 3 de la regla
        raise

def p_EXPRESION(p) :
    '''EXPRESION : EXP exp_final'''

def p_exp_final(p) :
    '''exp_final : relop EXP
                | empty'''

def p_relop(p) :
    '''relop : GT 
            | LT 
            | NE'''

def p_EXP(p) :
    '''EXP : TERMINO xtra_term'''

def p_xtra_term(p) :
    '''xtra_term : PLUS TERMINO xtra_term 
                | MINUS TERMINO xtra_term
                | empty'''

def p_TERMINO(p) :
    '''TERMINO : FACTOR xtra_factor'''

def p_xtra_factor(p) :
    '''xtra_factor : MULT FACTOR xtra_factor 
                    | DIV FACTOR xtra_factor
                    | empty'''

def p_FACTOR(p) :
    '''FACTOR : LPAREN EXPRESION RPAREN 
                | plus_minus var_cte
                | var_cte 
                | F_call'''

def p_plus_minus(p) :
    '''plus_minus : PLUS 
            | MINUS'''

def p_var_cte_id(p) :
    '''var_cte : ID'''
    try:
        func_dir.lookup_variable(p[1])
    except SemanticError as e:
        e.lineno = p.lineno(1)
        raise

def p_var_cte_cte(p) :
    '''var_cte : CTE'''
    
def p_CTE(p) :
    '''CTE : CTE_INT 
            | CTE_FLOAT'''

def p_Return(p) :
    '''Return : RETURN EXPRESION SEMICOLON'''

def p_empty(p):
    '''empty :'''

def p_error(p):
    if p:
        raise SyntaxError(f"Sintacticamente no bailamos las calmadas por culpa de '{p.value}' ({p.type}) en {p.lineno}")
    raise SyntaxError("Se acabo la fiesta y ni pusieron las calmadas")

parser = yacc.yacc(debug=True)

def parse(codigo):
    global func_dir                 
    func_dir = FunctionDirectory()
    lexer.lineno = 1
    return parser.parse(codigo, lexer=lexer)