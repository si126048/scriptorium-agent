"""A bounded propositional language. Only generated Lean code enters the compiler."""

import itertools
import re

from .domain import require

TOKEN = re.compile(r"\s*(->|[A-Z!&|()])")
PRECEDENCE = {"->": 1, "|": 2, "&": 3}


def parse(text):
    tokens = []
    position = 0
    while position < len(text):
        token = TOKEN.match(text, position)
        require(token, "仅支持大写字母、!、&、|、-> 和括号")
        tokens.append(token[1])
        position = token.end()
    require(len(tokens) <= 80, "单条公式最多 80 个符号")
    cursor = 0

    def expression(minimum):
        nonlocal cursor
        require(cursor < len(tokens), "公式缺少命题")
        token = tokens[cursor]
        cursor += 1
        if token == "(":
            left = expression(1)
            require(cursor < len(tokens) and tokens[cursor] == ")", "缺少右括号")
            cursor += 1
        elif token == "!":
            left = ("!", expression(4))
        else:
            require(token.isalpha(), "此处需要命题或括号")
            left = token
        while cursor < len(tokens) and PRECEDENCE.get(tokens[cursor], 0) >= minimum:
            op = tokens[cursor]
            cursor += 1
            right = expression(PRECEDENCE[op] + (op != "->"))
            left = (op, left, right)
        return left

    result = expression(1)
    require(cursor == len(tokens), "请检查括号及运算符")
    return result


def evaluate(tree, values):
    if isinstance(tree, str):
        return values[tree]
    op, left, *right = tree
    a = evaluate(left, values)
    if op == "!":
        return not a
    b = evaluate(right[0], values)
    return {"&": a and b, "|": a or b, "->": not a or b}[op]


def render(tree):
    if isinstance(tree, str):
        return "p" + tree
    op, left, *right = tree
    a = render(left)
    if op == "!":
        return "(!" + a + ")"
    b = render(right[0])
    if op == "->":
        return "((!" + a + ") || " + b + ")"
    return "(" + a + (" && " if op == "&" else " || ") + b + ")"


def compile_argument(premises, conclusion):
    require(1 <= len(premises) <= 8, "请填写 1 至 8 条前提")
    trees = [parse(line) for line in premises]
    result = parse(conclusion)
    symbols = sorted(set(re.findall("[A-Z]", " ".join([*premises, conclusion]))))
    require(1 <= len(symbols) <= 6, "最多使用六个命题符号")
    satisfied = 0
    witness = None
    for row in itertools.product((False, True), repeat=len(symbols)):
        values = dict(zip(symbols, row, strict=True))
        if all(evaluate(tree, values) for tree in trees):
            satisfied += 1
            if witness is None and not evaluate(result, values):
                witness = values
    names = ["p" + symbol for symbol in symbols]
    condition = " && ".join(render(tree) for tree in trees)
    theorem = "theorem research_argument (" + " ".join(names) + " : Bool) :\n"
    theorem += "    ((!(" + condition + ")) || " + render(result) + ") = true := by\n"
    theorem += "  " + " <;> ".join(["cases " + name for name in names] + ["decide"]) + "\n"
    theorem += "#print axioms research_argument\n"
    return {
        "symbols": symbols,
        "assignments": 2 ** len(symbols),
        "satisfying": satisfied,
        "counterexample": witness,
        "code": theorem,
    }
