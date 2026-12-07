"""
Caso de uso: isolar o funcionamento de cada agente em uma série própria.

A telemetria ao vivo mistura visão, fiscais e coordenador na mesma amostra.
Este módulo separa uma linha por agente, só com as métricas daquele agente,
para o relatório CSV e o dashboard individual.
"""

from typing import Dict, Iterable, List, Mapping, Sequence, Tuple


ORDEM_AGENTES: Tuple[str, ...] = (
    "visao",
    "fiscal_tancredo",
    "fiscal_joao_ouro",
    "coordenador",
)

ROTULOS_AGENTES: Dict[str, str] = {
    "visao": "Agente de Visão Computacional",
    "fiscal_tancredo": "Agente Fiscal 1 (Av. Tancredo Neves)",
    "fiscal_joao_ouro": "Agente Fiscal 2 (R. João Ouro + Alça)",
    "coordenador": "Agente Coordenador Preditivo",
}

COLUNAS_AGENTE: Dict[str, Tuple[str, ...]] = {
    "visao": (
        "tempo_s",
        "agente",
        "nome",
        "modo_controle",
        "veiculos_ativos",
        "infracoes_ativas",
        "carros",
        "motos",
        "onibus",
        "caminhoes",
        "metrica_principal",
        "metrica_principal_nome",
    ),
    "fiscal_tancredo": (
        "tempo_s",
        "agente",
        "nome",
        "modo_controle",
        "fila_m",
        "ocupacao_pct",
        "parados",
        "espera_max_s",
        "pressao",
        "metrica_principal",
        "metrica_principal_nome",
    ),
    "fiscal_joao_ouro": (
        "tempo_s",
        "agente",
        "nome",
        "modo_controle",
        "fila_m",
        "ocupacao_pct",
        "parados",
        "veiculos_alca",
        "espera_max_s",
        "pressao",
        "metrica_principal",
        "metrica_principal_nome",
    ),
    "coordenador": (
        "tempo_s",
        "agente",
        "nome",
        "modo_controle",
        "pressao_p1",
        "pressao_p2",
        "intervencoes",
        "regra_ativa",
        "comparativo",
        "metrica_principal",
        "metrica_principal_nome",
    ),
}


def _envelope(agente: str, tempo_s: int, modo_controle: str) -> dict:
    return {
        "tempo_s": int(tempo_s),
        "agente": agente,
        "nome": ROTULOS_AGENTES[agente],
        "modo_controle": modo_controle,
    }


def isolar_amostra(
    telemetria_agentes: Mapping[str, Mapping],
    tempo_s: int,
    modo_controle: str,
) -> List[dict]:
    """Devolve quatro registros, um por agente, sem métricas dos demais."""
    faltantes = [agente for agente in ORDEM_AGENTES if agente not in telemetria_agentes]
    if faltantes:
        raise KeyError(f"Telemetria sem os agentes: {', '.join(faltantes)}")

    visao = telemetria_agentes["visao"]
    fiscal_tancredo = telemetria_agentes["fiscal_tancredo"]
    fiscal_joao = telemetria_agentes["fiscal_joao_ouro"]
    coordenador = telemetria_agentes["coordenador"]
    tipos = visao.get("contagem_tipos", {})

    registro_visao = _envelope("visao", tempo_s, modo_controle)
    registro_visao.update(
        {
            "veiculos_ativos": int(visao.get("ativos", 0)),
            "infracoes_ativas": int(visao.get("infracoes_ativas", 0)),
            "carros": int(tipos.get("Carro", 0)),
            "motos": int(tipos.get("Moto", 0)),
            "onibus": int(tipos.get("Onibus", 0)),
            "caminhoes": int(tipos.get("Caminhao", 0)),
            "metrica_principal": int(visao.get("ativos", 0)),
            "metrica_principal_nome": "veiculos_ativos",
        }
    )

    registro_tancredo = _envelope("fiscal_tancredo", tempo_s, modo_controle)
    registro_tancredo.update(
        {
            "fila_m": float(fiscal_tancredo.get("fila_total_m", 0.0)),
            "ocupacao_pct": float(fiscal_tancredo.get("ocupacao_pct", 0.0)),
            "parados": int(fiscal_tancredo.get("parados", 0)),
            "espera_max_s": float(fiscal_tancredo.get("espera_max_s", 0.0)),
            "pressao": float(fiscal_tancredo.get("pressao", 0.0)),
            "metrica_principal": float(fiscal_tancredo.get("pressao", 0.0)),
            "metrica_principal_nome": "pressao_p1",
        }
    )

    registro_joao = _envelope("fiscal_joao_ouro", tempo_s, modo_controle)
    registro_joao.update(
        {
            "fila_m": float(fiscal_joao.get("fila_semaforo_m", 0.0)),
            "ocupacao_pct": float(fiscal_joao.get("ocupacao_pct", 0.0)),
            "parados": int(fiscal_joao.get("parados_semaforo", 0)),
            "veiculos_alca": int(fiscal_joao.get("veiculos_alca", 0)),
            "espera_max_s": float(fiscal_joao.get("espera_max_s", 0.0)),
            "pressao": float(fiscal_joao.get("pressao", 0.0)),
            "metrica_principal": float(fiscal_joao.get("pressao", 0.0)),
            "metrica_principal_nome": "pressao_p2",
        }
    )

    registro_coord = _envelope("coordenador", tempo_s, modo_controle)
    registro_coord.update(
        {
            "pressao_p1": float(fiscal_tancredo.get("pressao", 0.0)),
            "pressao_p2": float(fiscal_joao.get("pressao", 0.0)),
            "intervencoes": int(coordenador.get("intervencoes", 0)),
            "regra_ativa": str(coordenador.get("regra_ativa", "")),
            "comparativo": str(coordenador.get("comparativo", "")),
            "metrica_principal": int(coordenador.get("intervencoes", 0)),
            "metrica_principal_nome": "intervencoes",
        }
    )

    registros = [registro_visao, registro_tancredo, registro_joao, registro_coord]
    for registro in registros:
        colunas = COLUNAS_AGENTE[registro["agente"]]
        extras = set(registro) - set(colunas)
        if extras:
            raise ValueError(f"Colunas inesperadas em {registro['agente']}: {sorted(extras)}")
    return registros


def serie_por_agente(amostras: Iterable[Mapping]) -> Dict[str, List[dict]]:
    """Agrupa a série temporal, preservando a ordem dos quatro agentes."""
    grupos = {agente: [] for agente in ORDEM_AGENTES}
    for linha in amostras:
        agente = linha["agente"]
        if agente not in grupos:
            raise KeyError(f"Agente desconhecido no relatório: {agente}")
        grupos[agente].append(dict(linha))
    return grupos


def colunas_do_agente(agente: str) -> Sequence[str]:
    return COLUNAS_AGENTE[agente]
