
import sys
from lexer import tokenize
from parser import Parser
import semantic


def expr_to_str(e):
    if e is None:
        return ""
    if e["kind"] == "ID":
        return e["name"]
    if e["kind"] in ("NUM_INT", "NUM_FLOAT"):
        return e["literal"]
    if e["kind"] == "BINARY":
        return f"({expr_to_str(e['left'])} {e['op']} {expr_to_str(e['right'])})"
    return "?"


def print_ast(s, indent=0):
    if s is None:
        return
    pad = " " * indent
    kind = s["kind"]

    if kind == "DECL":
        line = f"{pad}{s['var_type']} {s['name']}"
        if s["init"] is not None:
            line += f" = {expr_to_str(s['init'])}"
        print(line + f";    [line {s['line']}]")

    elif kind == "ASSIGN":
        print(f"{pad}{s['name']} = {expr_to_str(s['value'])};    [line {s['line']}]")

    elif kind == "FOR":
        if s["init"] is None:
            init_str = ""
        elif s["init"]["kind"] == "DECL":
            init_str = f"{s['init']['var_type']} {s['init']['name']} = {expr_to_str(s['init']['init'])}"
        else:
            init_str = f"{s['init']['name']} = {expr_to_str(s['init']['value'])}"

        update_str = ""
        if s["update"] is not None:
            update_str = f"{s['update']['name']} = {expr_to_str(s['update']['value'])}"

        print(f"{pad}for ({init_str}; {expr_to_str(s['cond'])}; {update_str})    [line {s['line']}]")
        print_ast(s["body"], indent + 2)

    elif kind == "BLOCK":
        print(pad + "{")
        for st in s["stmts"]:
            print_ast(st, indent + 2)
        print(pad + "}")


def section(title):
    print(f"\n================ {title} ================")


def main():
    if len(sys.argv) < 2:
        print(f"Usage: python3 {sys.argv[0]} <source-file>")
        sys.exit(1)

    path = sys.argv[1]
    try:
        with open(path) as f:
            source = f.read()
    except OSError:
        print(f"Error: could not open file '{path}'")
        sys.exit(1)

    section(f"SOURCE FILE: {path}")
    print(source)

    # ---------------- Phase 1: Lexical Analysis ----------------
    tokens, lex_errors = tokenize(source)

    section("PHASE 1: TOKEN STREAM")
    for t in tokens:
        if t["type"] == "EOF":
            continue
        print(f"[{t['line']}:{t['col']}]  {t['type']}  '{t['lexeme']}'")

    section("PHASE 1: LEXICAL ERRORS")
    if not lex_errors:
        print("(none)")
    else:
        for e in lex_errors:
            print(f"Line {e['line']}, Col {e['col']}: {e['message']}")

    if lex_errors:
        print("\nLexical errors present -- stopping before syntax analysis.")
        sys.exit(1)

    # ---------------- Phase 2: Syntax Analysis ----------------
    parser = Parser(tokens)
    program = parser.parse_program()

    section("PHASE 2: LEFT-MOST DERIVATION")
    for step in parser.derivation:
        print(step)

    section("PHASE 2: SYNTAX ERRORS")
    if not parser.errors:
        print("(none) -- input is syntactically valid.")
    else:
        for e in parser.errors:
            print(f"Line {e['line']}, Col {e['col']}: {e['message']}")

    if parser.errors:
        print("\nSyntax errors present -- stopping before semantic analysis.")
        sys.exit(1)

    section("PHASE 2: PARSED PROGRAM (AST)")
    for s in program:
        print_ast(s)

    # ---------------- Phase 3: Semantic Analysis ----------------
    symtab, sem_errors = semantic.analyze(program)

    section("PHASE 3: SYMBOL TABLE")
    if not symtab:
        print("(no declared variables)")
    for name, entry in symtab.items():
        print(f"name: {name}   type: {entry['type']}   declared at line {entry['line']}")

    section("PHASE 3: SEMANTIC ERRORS")
    if not sem_errors:
        print("(none) -- no semantic errors detected.")
    else:
        for e in sem_errors:
            print(f"[{e['category']}] Line {e['line']}, Col {e['col']}: {e['message']}")

    print()
    sys.exit(0 if not sem_errors else 1)


if __name__ == "__main__":
    main()
