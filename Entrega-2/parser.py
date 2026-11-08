import ply.yacc as yacc
from scanner import tokens, lexer

def p_Program(p) :
    '''Program  : PROGRAM ID SEMICOLON vars funcs MAIN Body END '''

def p_vars(p) :
    '''vars  : VAR vars_def
            | empty'''

def p_vars_def(p) :
    '''vars_def  : ID more_vars COLON TYPE SEMICOLON more_vars_def'''

def p_more_vars(p) :
    '''more_vars  : COMMA ID more_vars
                | empty'''

def p_more_vars_def(p) :
    '''more_vars_def  : vars_def
                    | empty'''

def p_TYPE(p) :
    '''TYPE  : INT 
            | FLOAT
    '''

def p_funcs(p) :
    '''funcs  : FUNCTIONS funcs
            | empty'''

def p_FUNCTIONS(p) :
    '''FUNCTIONS  : tipo_func ID LPAREN params RPAREN LBRACKET vars Body RBRACKET SEMICOLON'''

def p_tipo_func(p) :
    '''tipo_func  : VOID 
                    | TYPE'''

def p_params(p) :
    '''params  : def_ids
            | empty'''

def p_def_ids(p) :
    '''def_ids  : ID COLON TYPE more_def_ids'''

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

def p_CONDITION(p) :
    '''CONDITION : IF LPAREN EXPRESION RPAREN statement else SEMICOLON'''

def p_else(p) :
    '''else : ELSE statement
            | empty'''

def p_CYCLE(p) :
    '''CYCLE : WHILE LPAREN EXPRESION RPAREN DO statement SEMICOLON'''

def p_F_call(p) :
    '''F_call : ID LPAREN ope_expresion RPAREN'''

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

def p_var_cte(p) :
    '''var_cte : ID 
            | CTE'''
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