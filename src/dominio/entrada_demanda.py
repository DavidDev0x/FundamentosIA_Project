"""
Entrada textual da demanda da simulação.

Formas aceitas:
- quantidade exata de veículos: ``40``, ``40v`` ou ``v=40`` (0 a 80);
- taxa de demanda: ``1.5``, ``1.5x`` ou ``t=1.5`` (0.1x a 3.0x).

Um número inteiro sem sufixo é quantidade. Um número com ponto decimal,
ou com o sufixo ``x``, é taxa.
"""

import re

QUANTIDADE_MAX = 80
TAXA_MIN = 0.1
TAXA_MAX = 3.0

_QUANTIDADE_EXPLICITA = re.compile(r"(?:v=)?(\d+)v|v=(\d+)")
_TAXA_EXPLICITA = re.compile(r"(?:t=)?(\d+(?:\.\d+)?)x|t=(\d+(?:\.\d+)?)")
_INTEIRO = re.compile(r"\d+")
_DECIMAL = re.compile(r"\d+\.\d+")


class EntradaDemandaInvalida(ValueError):
    """O texto digitado não é uma quantidade de veículos nem uma taxa de demanda."""


def _normalizar(texto: str) -> str:
    return (texto or "").strip().lower().replace(" ", "").replace(",", ".")


def _validar_quantidade(quantidade: int) -> int:
    if quantidade < 0 or quantidade > QUANTIDADE_MAX:
        raise EntradaDemandaInvalida(
            f"A quantidade deve ficar entre 0 e {QUANTIDADE_MAX} veiculos."
        )
    return quantidade


def _validar_taxa(taxa: float) -> float:
    if taxa < TAXA_MIN or taxa > TAXA_MAX:
        raise EntradaDemandaInvalida(
            f"A taxa deve ficar entre {TAXA_MIN:.1f}x e {TAXA_MAX:.1f}x."
        )
    return taxa


def interpretar_entrada_demanda(texto: str) -> dict:
    """Traduz o texto do campo para quantidade exata ou taxa de fluxo."""
    bruto = _normalizar(texto)
    if not bruto:
        raise EntradaDemandaInvalida(
            "Informe a quantidade de veiculos (ex.: 40v) ou a taxa de demanda (ex.: 1.5x)."
        )

    quantidade = _QUANTIDADE_EXPLICITA.fullmatch(bruto)
    if quantidade:
        valor = next(grupo for grupo in quantidade.groups() if grupo is not None)
        return {
            "modo": "quantidade",
            "quantidade_veiculos": _validar_quantidade(int(valor)),
        }

    taxa = _TAXA_EXPLICITA.fullmatch(bruto)
    if taxa:
        valor = next(grupo for grupo in taxa.groups() if grupo is not None)
        return {"modo": "taxa", "taxa_fluxo": _validar_taxa(float(valor))}

    if _INTEIRO.fullmatch(bruto):
        return {
            "modo": "quantidade",
            "quantidade_veiculos": _validar_quantidade(int(bruto)),
        }

    if _DECIMAL.fullmatch(bruto):
        return {"modo": "taxa", "taxa_fluxo": _validar_taxa(float(bruto))}

    raise EntradaDemandaInvalida(
        "Use 40 ou 40v para a quantidade exata, ou 1.5x para a taxa de demanda."
    )


def aplicar_no_mundo(mundo, texto: str) -> dict:
    """Aplica o texto no mundo. Quantidade e taxa são alternativas."""
    pedido = interpretar_entrada_demanda(texto)
    if pedido["modo"] == "quantidade":
        mundo.quantidade_alvo = pedido["quantidade_veiculos"]
    else:
        mundo.quantidade_alvo = None
        mundo.taxa_fluxo = pedido["taxa_fluxo"]
    return pedido


def descrever_pedido(pedido: dict) -> str:
    if pedido["modo"] == "quantidade":
        return f"Quantidade definida: {pedido['quantidade_veiculos']} veiculos."
    return f"Taxa de demanda definida: {pedido['taxa_fluxo']:.2f}x."
