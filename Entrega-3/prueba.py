from parser import parse

codigo = """
program P;
var A, B, C, D, E: int;
main {
    A = A + B * C - D * E;
}
end
"""

gen = parse(codigo)
print(gen)
print("PilaO:", gen.PilaO)
print("POper:", gen.POper)