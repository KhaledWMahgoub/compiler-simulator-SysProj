def analyze(program):
    """Returns (symbol_table, errors). symbol_table maps
    name -> {'type', 'line'}. errors is a list of
    {'category', 'message', 'line', 'col'} dicts."""
    symtab = {}
    errors = []

    def infer_type(expr):
        if expr is None:
            return "int"
        kind = expr["kind"]

        if kind == "ID":
            entry = symtab.get(expr["name"])
            if entry is None:
                errors.append({"category": "Undeclared Variable",
                               "message": f"Variable '{expr['name']}' is used before being declared",
                               "line": expr["line"], "col": expr["col"]})
                return "int"  # assume int so checking can continue
            return entry["type"]

        if kind == "NUM_INT":
            return "int"
        if kind == "NUM_FLOAT":
            return "float"

        if kind == "BINARY":
            left_t = infer_type(expr["left"])
            right_t = infer_type(expr["right"])

            if expr["op"] == "%":
                if left_t == "float" or right_t == "float":
                    errors.append({"category": "Invalid Operand Type",
                                   "message": f"Operator '%' requires integer operands, "
                                              f"got '{left_t}' and '{right_t}'",
                                   "line": expr["line"], "col": expr["col"]})
                return "int"

            # Arithmetic (+ - * /) and relational (< > <= >= == !=):
            # standard C-style promotion -- either side float => float.
            return "float" if (left_t == "float" or right_t == "float") else "int"

        return "int"

    def visit_stmt(s):
        if s is None:
            return
        kind = s["kind"]

        if kind == "DECL":
            if s["name"] in symtab:
                existing = symtab[s["name"]]
                errors.append({"category": "Duplicate Declaration",
                               "message": f"Identifier '{s['name']}' is already declared "
                                          f"(first declared at line {existing['line']})",
                               "line": s["line"], "col": s["col"]})
            else:
                symtab[s["name"]] = {"type": s["var_type"], "line": s["line"]}

            if s["init"] is not None:
                init_type = infer_type(s["init"])
                if s["var_type"] == "int" and init_type == "float":
                    errors.append({"category": "Type Incompatibility",
                                   "message": f"Cannot initialize int variable '{s['name']}' "
                                              f"with a float-valued expression "
                                              f"(no implicit narrowing in this subset)",
                                   "line": s["line"], "col": s["col"]})

        elif kind == "ASSIGN":
            entry = symtab.get(s["name"])
            value_type = infer_type(s["value"])
            if entry is None:
                errors.append({"category": "Undeclared Variable",
                               "message": f"Variable '{s['name']}' is used before being declared",
                               "line": s["line"], "col": s["col"]})
            elif entry["type"] == "int" and value_type == "float":
                errors.append({"category": "Type Incompatibility",
                               "message": f"Cannot assign a float-valued expression to int "
                                          f"variable '{s['name']}' (no implicit narrowing in this subset)",
                               "line": s["line"], "col": s["col"]})

        elif kind == "FOR":
            visit_stmt(s["init"])
            infer_type(s["cond"])
            visit_stmt(s["update"])
            visit_stmt(s["body"])

        elif kind == "BLOCK":
            for st in s["stmts"]:
                visit_stmt(st)

    for stmt in program:
        visit_stmt(stmt)

    return symtab, errors
