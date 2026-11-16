import ply.lex as lex
from ply.lex import TOKEN

# 1. Palabras reservadas
reserved = {
    'program': 'PROGRAM', 'main': 'MAIN', 'end': 'END',
    'var': 'VAR', 'int': 'INT', 'float': 'FLOAT', 'void': 'VOID',
    'print': 'PRINT', 'read': 'READ',
    'while': 'WHILE', 'do': 'DO', 'if': 'IF', 'else': 'ELSE', 'return': 'RETURN',
}

# 2. Auxiliares

digit = r'[0-9]'
lowercase = r'[a-z]'
uppercase = r'[A-Z]'
letter      = rf'({lowercase}|{uppercase})'

ID_RE = rf'{uppercase}({letter}|{digit})*' 
CTE_INT_RE = rf'{digit}+'
CTE_FLOAT_RE = rf'{digit}+\.{digit}+'
CTE_STRING_RE = r'"[^"\n]*"'
COMMENT_RE = r'merm\b.*'
RESERVED_RE = rf'{lowercase}+'

# 3. Literales

t_PLUS      = r'\+'
t_MINUS     = r'-'
t_MULT      = r'\*'
t_DIV       = r'/'
t_ASSIGN    = r'='
t_GT        = r'>'
t_LT        = r'<'
t_NE        = r'!='
t_SEMICOLON = r';'
t_COMMA     = r','
t_COLON     = r':'
t_LPAREN    = r'\('
t_RPAREN    = r'\)'
t_LBRACKET  = r'\['
t_RBRACKET  = r'\]'
t_LBRACE    = r'\{'
t_RBRACE    = r'\}'
t_ignore     = ' \t'

# 4. Tokens

tokens = [
    'PROGRAM',
    'MAIN',
    'END',
    'VAR',
    'INT',
    'FLOAT',
    'VOID',
    'PRINT',
    'READ',
    'WHILE',
    'DO',
    'IF',
    'ELSE',
    'RETURN',
    'ID', 
    'CTE_INT',
    'CTE_FLOAT',
    'CTE_STRING',
    'NE',
    'PLUS', 
    'MINUS',
    'MULT',
    'DIV',
    'ASSIGN',
    'GT',
    'LT',
    'SEMICOLON', 
    'COMMA', 
    'COLON',
    'LPAREN', 
    'RPAREN', 
    'LBRACKET', 
    'RBRACKET', 
    'LBRACE', 
    'RBRACE',
]

@TOKEN(COMMENT_RE)
def t_COMMENT(t):
    pass

# Constants
@TOKEN(CTE_FLOAT_RE)
def t_CTE_FLOAT(t):
    t.value = float(t.value)
    return t

@TOKEN(CTE_INT_RE)
def t_CTE_INT(t):
    t.value = int(t.value)
    return t

@TOKEN(CTE_STRING_RE)
def t_CTE_STRING(t):
    t.value = t.value[1:-1] 
    return t

# ID Definition

@TOKEN(ID_RE)
def t_ID(t):
    return t

# Reserved Words Definition

@TOKEN(RESERVED_RE)
def t_RESERVED(t):
    if t.value in reserved:
        t.type = reserved[t.value]
        return t
    raise ValueError(f"Lexicamente no bailamos las calmadas '{t.value}' en la linea {t.lexer.lineno}, no es parte del lenguaje")

# Handling of Newlines and Spces

def t_newline(t):
    r'\n+'
    t.lexer.lineno += len(t.value)

def t_error(t):
    raise ValueError(f" '{t.value[0]}' palabra inexistente en la linea {t.lexer.lineno}")
    
lexer = lex.lex()

def scan(text):
    lexer.lineno = 1
    lexer.input(text)
    return [(tok.lineno, tok.type, tok.value) for tok in lexer]
