"""Calculadora do lançador. Só números e operações conhecidas; nunca executa o texto digitado."""
import ast
import math
import operator
import re

_OPERACOES = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
              ast.Mod: operator.mod, ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}
_NOMES = {"pi": math.pi, "e": math.e}
_FUNCOES = {"raiz": math.sqrt, "sqrt": math.sqrt, "abs": abs, "log": math.log10, "ln": math.log,
            "sen": math.sin, "sin": math.sin, "cos": math.cos, "tan": math.tan}


def _preparar(texto):
    t = texto.strip().lower().removeprefix("=")
    # 1.234,56 -> 1234.56 (ponto só é milhar quando vem em grupos de três)
    t = re.sub(r"(?<![\d.,])\d{1,3}(?:\.\d{3})+(?![\d.])", lambda m: m.group().replace(".", ""), t)
    t = t.replace(",", ".").replace("×", "*").replace("÷", "/").replace("^", "**").replace("√", "raiz")
    t = re.sub(r"(?<=[\d)])\s*x\s*(?=[\d(])", "*", t)
    t = re.sub(r"%\s*de\s+", "/100*", t)
    soma = re.fullmatch(r"(.+?)([+-])\s*(\d+(?:\.\d+)?)\s*%", t)
    if soma:  # 200 + 10% = 220
        return f"({soma[1]})*(1{soma[2]}{soma[3]}/100)"
    return re.sub(r"(\d+(?:\.\d+)?)\s*%(?!\s*[\d(])", r"(\1/100)", t)


def _valor(no):
    if isinstance(no, ast.Constant) and type(no.value) in (int, float):
        return float(no.value)  # tudo em ponto flutuante: 9**9**9 estoura na hora em vez de travar
    if isinstance(no, ast.BinOp) and type(no.op) in _OPERACOES:
        return _OPERACOES[type(no.op)](_valor(no.left), _valor(no.right))
    if isinstance(no, ast.UnaryOp) and type(no.op) in _OPERACOES:
        return _OPERACOES[type(no.op)](_valor(no.operand))
    if isinstance(no, ast.Name) and no.id in _NOMES:
        return _NOMES[no.id]
    if isinstance(no, ast.Call) and isinstance(no.func, ast.Name) and no.func.id in _FUNCOES \
            and len(no.args) == 1 and not no.keywords:
        return float(_FUNCOES[no.func.id](_valor(no.args[0])))
    raise ValueError("não é uma conta")


def calcular(texto):
    """Devolve o resultado escrito em português, ou None se o texto não for uma conta."""
    if len(texto) > 100 or not re.search(r"\d|pi", texto.lower()):
        return None
    try:
        arvore = ast.parse(_preparar(texto).strip(), mode="eval").body
        if isinstance(arvore, (ast.Constant, ast.Name)) and not texto.strip().startswith("="):
            return None  # um número sozinho não é conta
        r = _valor(arvore)
        if isinstance(r, complex) or not math.isfinite(r):
            return None
    except (SyntaxError, ValueError, TypeError, ZeroDivisionError, OverflowError, RecursionError, MemoryError):
        return None
    s = f"{r:.12g}"
    return ("0" if s == "-0" else s).replace(".", ",")
