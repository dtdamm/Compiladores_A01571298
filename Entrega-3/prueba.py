from parser import parse

codigo = """
program Error;
var A, B: int;
    F: float;
main {
    A = 5;
    F = A;
    B = A / 2;
}
end
"""

try:
    gen = parse(codigo)
    print(gen)
    print("PilaO:", gen.PilaO)
    print("POper:", gen.POper)
    print("PSaltos:", gen.PSaltos)
except Exception as e:
    print("Error:", e)