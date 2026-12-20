"""
Phase 2: Syntax Analysis (Recursive-Descent Parser) + Left-Most Derivation

Grammar (left recursion already removed, matches the technique from

    Program          -> Stmt-List
    Stmt-List        -> Stmt Stmt-List | eps
    Stmt             -> Decl-Stmt | Assign-Stmt | For-Stmt | Block
    Block            -> { Stmt-List }

    Decl-Stmt        -> Type id Decl-Tail ;
    Decl-Stmt-NoSemi -> Type id Decl-Tail
    Decl-Tail        -> = Expr | eps
    Type             -> int | float

    Assign-Stmt        -> id = Expr ;
    Assign-Stmt-NoSemi -> id = Expr

    For-Stmt   -> for ( For-Init ; Rel-Expr ; For-Update ) Block
    For-Init   -> Decl-Stmt-NoSemi | Assign-Stmt-NoSemi | eps
    For-Update -> Assign-Stmt-NoSemi | eps

    Expr   -> Term Expr'
    Expr'  -> + Term Expr' | - Term Expr' | eps
    Term   -> Factor Term'
    Term'  -> * Factor Term' | / Factor Term' | % Factor Term' | eps
    Factor -> ( Expr ) | id | num

    Rel-Expr -> Expr Rel-Op Expr
    Rel-Op   -> < | > | <= | >= | == | !=

AST nodes are plain dicts tagged with a 'kind' field -- no node classes.
"""

REL_OPS = {"LT": "<", "GT": ">", "LE": "<=", "GE": ">=", "EQ": "==", "NE": "!="}


class ParseError(Exception):
    """Raised internally the moment a syntax error is found; caught in
    parse_program() so the caller gets back the collected error list
    instead of a crash."""
    pass


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.errors = []
        self.derivation = []   # list of "LHS -> RHS    =>    sentential form" strings
        self.form = []         # current sentential form (list of grammar symbol names)

    # ---------- token stream helpers ----------

    def peek(self):
        return self.tokens[self.pos]

    def advance(self):
        tok = self.tokens[self.pos]
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return tok

    def check(self, ttype): #by4oof what is the type of this token
        return self.peek()["type"] == ttype

    def expect(self, ttype, symbol_name):
        if not self.check(ttype):
            self._fail(f"Unexpected token '{self.peek()['lexeme']}' "
                       f"({self.peek()['type']}); expected '{symbol_name}'")
        return self.advance()

    def _fail(self, message):
        tok = self.peek()
        self.errors.append({"message": message, "line": tok["line"], "col": tok["col"]})
        raise ParseError()

    # ---------- Left-Most Derivation tracking ----------

    def apply(self, lhs, rhs):
        """Expand `lhs` in the current sentential form into `rhs` (a list
        of symbol names; empty list = epsilon production), and record the
        resulting form as one derivation step."""
        idx = self.form.index(lhs)
        self.form[idx:idx + 1] = rhs

        rhs_str = " ".join(rhs) if rhs else "\u03b5"   # epsilon
        form_str = " ".join(self.form) if self.form else "\u03b5"
        self.derivation.append(f"{lhs} -> {rhs_str}    =>    {form_str}")

    # ---------- entry point ----------

    def parse_program(self):
        self.form = ["Program"]
        self.derivation = []
        self.errors = []
        stmts = []
        try:
            self.apply("Program", ["Stmt-List"])
            stmts = self.parse_stmt_list()
            if not self.check("EOF"):
                self._fail(f"Unexpected token '{self.peek()['lexeme']}' after end of program")
        except ParseError:
            pass  # error already recorded; return whatever parsed so far
        return stmts

    # Stmt-List -> Stmt Stmt-List | eps     FIRST(Stmt) = {int, float, id, for, '{'}
    def parse_stmt_list(self):
        starts_stmt = self.peek()["type"] in ("KW_INT", "KW_FLOAT", "ID", "KW_FOR", "LBRACE")
        if starts_stmt:
            self.apply("Stmt-List", ["Stmt", "Stmt-List"])
            first = self.parse_stmt()
            rest = self.parse_stmt_list()
            return [first] + rest
        self.apply("Stmt-List", [])
        return []

    # Stmt -> Decl-Stmt | Assign-Stmt | For-Stmt | Block
    def parse_stmt(self):
        t = self.peek()["type"]
        if t in ("KW_INT", "KW_FLOAT"):
            self.apply("Stmt", ["Decl-Stmt"])
            return self.parse_decl_stmt(consume_semi=True)
        if t == "ID":
            self.apply("Stmt", ["Assign-Stmt"])
            return self.parse_assign_stmt(consume_semi=True)
        if t == "KW_FOR":
            self.apply("Stmt", ["For-Stmt"])
            return self.parse_for_stmt()
        if t == "LBRACE":
            self.apply("Stmt", ["Block"])
            return self.parse_block()
        self._fail(f"Unexpected token '{self.peek()['lexeme']}'; "
                   f"expected a declaration, assignment, for-loop, or '{{'")

    # Block -> { Stmt-List }
    def parse_block(self):
        self.apply("Block", ["{", "Stmt-List", "}"])
        brace = self.expect("LBRACE", "{")
        stmts = self.parse_stmt_list()
        self.expect("RBRACE", "}")
        return {"kind": "BLOCK", "line": brace["line"], "col": brace["col"], "stmts": stmts}

    # Type -> int | float
    def parse_type(self):
        if self.check("KW_INT"):
            self.apply("Type", ["int"])
            self.expect("KW_INT", "int")
            return "int"
        if self.check("KW_FLOAT"):
            self.apply("Type", ["float"])
            self.expect("KW_FLOAT", "float")
            return "float"
        self._fail(f"Unexpected token '{self.peek()['lexeme']}'; expected 'int' or 'float'")

    # Decl-Stmt -> Type id Decl-Tail ;   (or Decl-Stmt-NoSemi, used in a for-header)
    def parse_decl_stmt(self, consume_semi):
        if consume_semi:
            self.apply("Decl-Stmt", ["Type", "id", "Decl-Tail", ";"])
        else:
            self.apply("Decl-Stmt-NoSemi", ["Type", "id", "Decl-Tail"])

        start = self.peek()
        var_type = self.parse_type()
        id_tok = self.expect("ID", "id")

        init = None
        if self.check("ASSIGN"):
            self.apply("Decl-Tail", ["=", "Expr"])
            self.expect("ASSIGN", "=")
            init = self.parse_expr()
        else:
            self.apply("Decl-Tail", [])

        if consume_semi:
            self.expect("SEMI", ";")

        return {"kind": "DECL", "line": start["line"], "col": start["col"],
                "var_type": var_type, "name": id_tok["lexeme"], "init": init}

    # Assign-Stmt -> id = Expr ;   (or Assign-Stmt-NoSemi, used in a for-header)
    def parse_assign_stmt(self, consume_semi):
        if consume_semi:
            self.apply("Assign-Stmt", ["id", "=", "Expr", ";"])
        else:
            self.apply("Assign-Stmt-NoSemi", ["id", "=", "Expr"])

        id_tok = self.expect("ID", "id")
        self.expect("ASSIGN", "=")
        value = self.parse_expr()
        if consume_semi:
            self.expect("SEMI", ";")

        return {"kind": "ASSIGN", "line": id_tok["line"], "col": id_tok["col"],
                "name": id_tok["lexeme"], "value": value}

    # For-Stmt -> for ( For-Init ; Rel-Expr ; For-Update ) Block
    def parse_for_stmt(self):
        self.apply("For-Stmt", ["for", "(", "For-Init", ";", "Rel-Expr", ";",
                                 "For-Update", ")", "Block"])
        for_tok = self.expect("KW_FOR", "for")
        self.expect("LPAREN", "(")

        init = None
        if self.peek()["type"] in ("KW_INT", "KW_FLOAT"):
            self.apply("For-Init", ["Decl-Stmt-NoSemi"])
            init = self.parse_decl_stmt(consume_semi=False)
        elif self.peek()["type"] == "ID":
            self.apply("For-Init", ["Assign-Stmt-NoSemi"])
            init = self.parse_assign_stmt(consume_semi=False)
        else:
            self.apply("For-Init", [])
        self.expect("SEMI", ";")

        cond = self.parse_rel_expr()
        self.expect("SEMI", ";")

        update = None
        if self.peek()["type"] == "ID":
            self.apply("For-Update", ["Assign-Stmt-NoSemi"])
            update = self.parse_assign_stmt(consume_semi=False)
        else:
            self.apply("For-Update", [])
        self.expect("RPAREN", ")")

        body = self.parse_block()
        return {"kind": "FOR", "line": for_tok["line"], "col": for_tok["col"],
                "init": init, "cond": cond, "update": update, "body": body}

    # ---------- expressions ----------

    def parse_expr(self):
        self.apply("Expr", ["Term", "Expr'"])
        left = self.parse_term()
        return self.parse_expr_prime(left)

    def parse_expr_prime(self, left):
        t = self.peek()
        if t["type"] in ("PLUS", "MINUS"):
            self.apply("Expr'", [t["lexeme"], "Term", "Expr'"])
            self.advance()
            right = self.parse_term()
            node = {"kind": "BINARY", "op": t["lexeme"], "left": left, "right": right,
                    "line": left["line"], "col": left["col"]}
            return self.parse_expr_prime(node)
        self.apply("Expr'", [])
        return left

    def parse_term(self):
        self.apply("Term", ["Factor", "Term'"])
        left = self.parse_factor()
        return self.parse_term_prime(left)

    def parse_term_prime(self, left):
        t = self.peek()
        if t["type"] in ("STAR", "SLASH", "PERCENT"):
            self.apply("Term'", [t["lexeme"], "Factor", "Term'"])
            self.advance()
            right = self.parse_factor()
            node = {"kind": "BINARY", "op": t["lexeme"], "left": left, "right": right,
                    "line": left["line"], "col": left["col"]}
            return self.parse_term_prime(node)
        self.apply("Term'", [])
        return left

    def parse_factor(self):
        t = self.peek()
        if t["type"] == "LPAREN":
            self.apply("Factor", ["(", "Expr", ")"])
            self.advance()
            inner = self.parse_expr()
            self.expect("RPAREN", ")")
            return inner
        if t["type"] == "ID":
            self.apply("Factor", ["id"])
            self.advance()
            return {"kind": "ID", "name": t["lexeme"], "line": t["line"], "col": t["col"]}
        if t["type"] in ("NUM_INT", "NUM_FLOAT"):
            self.apply("Factor", ["num"])
            self.advance()
            return {"kind": t["type"], "literal": t["lexeme"], "line": t["line"], "col": t["col"]}
        self._fail(f"Unexpected token '{t['lexeme']}'; expected '(', an identifier, or a number")

    # Rel-Expr -> Expr Rel-Op Expr   (used only in the for-loop condition)
    def parse_rel_expr(self):
        self.apply("Rel-Expr", ["Expr", "Rel-Op", "Expr"])
        left = self.parse_expr()
        t = self.peek()
        if t["type"] not in REL_OPS:
            self._fail(f"Unexpected token '{t['lexeme']}'; expected a relational "
                       f"operator (< > <= >= == !=)")
        op = REL_OPS[t["type"]]
        self.apply("Rel-Op", [op])
        self.advance()
        right = self.parse_expr()
        return {"kind": "BINARY", "op": op, "left": left, "right": right,
                "line": left["line"], "col": left["col"]}
