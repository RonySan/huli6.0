"""Aceita somente números, parênteses, as quatro operações e porcentagem."""

import ast
import operator
import re
from decimal import Decimal, DecimalException

NAME = "calculadora"
DESCRIPTION = "Quatro operações e porcentagem, com prioridade e parênteses"
EXAMPLE = "Calcule 15% de 200"
OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


def evaluate(node, expression):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return Decimal(ast.get_source_segment(expression, node))
    if isinstance(node, ast.UnaryOp) and type(node.op) in (ast.USub, ast.UAdd):
        value = evaluate(node.operand, expression)
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        return OPS[type(node.op)](evaluate(node.left, expression), evaluate(node.right, expression))
    raise ValueError("Operação inválida")


def run(text, memory, now):
    # O reconhecimento de voz pode pontuar uma pausa logo depois do número.
    text = re.sub(r"(?<=\d)[,.]?\s+por\s+cento\b", "%", text, flags=re.I)
    text = re.sub(r"(?<=\d)\s*(?:x|vezes)\s*(?=\d)", " * ", text, flags=re.I)
    match = re.fullmatch(
        r"(?:calcule|calcular|quanto (?:[eé]|d[aá]))[: ]+(.+)", text, re.IGNORECASE
    )
    if (
        not match
        and not re.fullmatch(r"\d[\d., */()+\-%]*[%+*/\-][\d., */()+\-%]*", text)
        and not re.fullmatch(
            r"\d+(?:[.,]\d+)?\s*%\s+de\s+(?:\([^()]*\)|\d+(?:[.,]\d+)?)", text, re.IGNORECASE
        )
    ):
        return None
    expression = (match[1] if match else text).strip().rstrip("?.!").strip()
    if match and text.lower().startswith("quanto ") and not re.match(r"[\d(.,+%-]", expression):
        return None
    if len(expression)>300:
        return "Confira a expressão. O limite é de 300 caracteres."
    expression = expression.replace(",", ".").replace("×", "*").replace("÷", "/")
    # Porcentagem vira aritmética comum antes da análise segura (sem eval):
    # "15% de 200" -> "((15/100)*200)"; "15%" sozinho -> "((15)/100)".
    expression = re.sub(
        r"(\d+(?:\.\d+)?)\s*%\s+de\s+(\([^()]*\)|\d+(?:\.\d+)?)",
        r"((\1/100)*\2)",
        expression,
        flags=re.IGNORECASE,
    )
    expression = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"((\1)/100)", expression)
    if (
        expression.isascii()
        and len(expression) <= 300
        and re.fullmatch(r"[\d. */()+\-]+", expression)
    ):
        try:
            value = evaluate(ast.parse(expression, mode="eval").body, expression)
            return "Resultado: " + format(value.normalize(), "f").replace(".", ",")
        except (DecimalException, ValueError, SyntaxError, ZeroDivisionError):
            pass
    return "Confira os números, os parênteses e a divisão por zero. Use +, -, *, / ou %."
