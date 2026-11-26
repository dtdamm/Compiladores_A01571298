from parser import parse

codigo = """
program Prueba;
var A, B : int;
    C : float;

int Mayor(X : int, Y : int)
[
    {
        if (X > Y) [
            return X;
        ] else [
            return Y;
        ];
    }
];

void Muestra(N : int, F : float)
[
    var I : int;
    {
        I = 0;
        while (I < N) do [
            print(F);
            I = I + 1;
        ];
    }
];

main
{
    A = 3;
    B = 7;
    C = 2.5;
    A = Mayor(A, B) - 4;
    Muestra(A, C);
    Muestra(Mayor(A, 2), C + 1);

    merm cuad: ("GOTO", None, None, 15)
    merm cuad: (">", "X", "Y", "t1")
    merm cuad: ("GOTOF", "t1", None, 5)
    merm cuad: ("RETURN", None, None, "X")
    merm cuad: ("GOTO", None, None, 6)
    merm cuad: ("RETURN", None, None, "Y")
    merm cuad: ("ENDFUNC", None, None, None)
    merm cuad: ("=", "0", None, "I")
    merm cuad: ("<", "I", "N", "t2")
    merm cuad: ("GOTOF", "t2", None, 14)
    merm cuad: ("print", None, None, "F")
    merm cuad: ("+", "I", "1", "t3")
    merm cuad: ("=", "t3", None, "I")
    merm cuad: ("GOTO", None, None, 8)
    merm cuad: ("ENDFUNC", None, None, None)
    merm cuad: ("=", "3", None, "A")
    merm cuad: ("=", "7", None, "B")
    merm cuad: ("=", "2.5", None, "C")
    merm cuad: ("ERA", None, None, "Mayor")
    merm cuad: ("PARAM", "A", None, 1)
    merm cuad: ("PARAM", "B", None, 2)
    merm cuad: ("GOSUB", "Mayor", None, 1)
    merm cuad: ("=", "Mayor", None, "t4")
    merm cuad: ("-", "t4", "4", "t5")
    merm cuad: ("=", "t5", None, "A")
    merm cuad: ("ERA", None, None, "Muestra")
    merm cuad: ("PARAM", "A", None, 1)
    merm cuad: ("PARAM", "C", None, 2)
    merm cuad: ("GOSUB", "Muestra", None, 7)
    merm cuad: ("ERA", None, None, "Muestra")
    merm cuad: ("ERA", None, None, "Mayor")
    merm cuad: ("PARAM", "A", None, 1)
    merm cuad: ("PARAM", "2", None, 2)
    merm cuad: ("GOSUB", "Mayor", None, 1)
    merm cuad: ("=", "Mayor", None, "t6")
    merm cuad: ("PARAM", "t6", None, 1)
    merm cuad: ("+", "C", "1", "t7")
    merm cuad: ("PARAM", "t7", None, 2)
    merm cuad: ("GOSUB", "Muestra", None, 7)
    merm cuad: ("END", None, None, None)
}
end
"""

try:
    gen = parse(codigo)
    print(gen.format_quads(legible=True))  
    print()
    print(gen.format_quads())               
    print("PilaO:", gen.PilaO)
    print("POper:", gen.POper)
    print("PSaltos:", gen.PSaltos)

    print("\nConstantes:", gen.memoria.constantes)
    from parser import func_dir
    for nombre, f in func_dir.functions.items():
        print(nombre, f["resources"])
    print("main", func_dir.main_resources)
except Exception as e:
    print("Error:", e)