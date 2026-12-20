
import re

KEYWORDS = {"int": "KW_INT", "float": "KW_FLOAT", "for": "KW_FOR"}

TOKEN_SPEC = [
    ("NUM_FLOAT", r"\d+\.\d+"),
    ("NUM_INT",   r"\d+"),
    ("ID",        r"[A-Za-z_]\w*"),
    ("LE", r"<="), ("GE", r">="), ("EQ", r"=="), ("NE", r"!="),
    ("LT", r"<"),  ("GT", r">"),
    ("ASSIGN", r"="),
    ("PLUS", r"\+"), ("MINUS", r"-"), ("STAR", r"\*"), ("SLASH", r"/"), ("PERCENT", r"%"),
    ("LPAREN", r"\("), ("RPAREN", r"\)"),
    ("LBRACE", r"\{"), ("RBRACE", r"\}"),
    ("SEMI", r";"),
    ("COMMENT", r"//[^\n]*"),
    ("NEWLINE", r"\n"),
    ("SKIP", r"[ \t\r]+"),
    ("MISMATCH", r"."),   # anything else: one invalid character
]

_master_re = re.compile("|".join(f"(?P<{name}>{pattern})" for name, pattern in TOKEN_SPEC))


def tokenize(source):
    """Returns (tokens, errors). `errors` is a list of lexical errors found;
    scanning continues past a bad character so all errors are reported in
    one pass, not just the first."""
    tokens = []
    errors = []
    line = 1
    line_start = 0

    for m in _master_re.finditer(source):
        kind = m.lastgroup
        value = m.group()
        col = m.start() - line_start + 1

        if kind == "NEWLINE":
            line += 1
            line_start = m.end()
            continue
        if kind in ("SKIP", "COMMENT"):
            continue
        if kind == "ID":
            kind = KEYWORDS.get(value, "ID")
        if kind == "MISMATCH":
            errors.append({"message": f"Invalid character '{value}'", "line": line, "col": col})
            continue

        tokens.append({"type": kind, "lexeme": value, "line": line, "col": col})

    tokens.append({"type": "EOF", "lexeme": "", "line": line, "col": 0})
    return tokens, errors
