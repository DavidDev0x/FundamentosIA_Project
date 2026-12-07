"""Testes do relatório e do dashboard isolados de cada agente."""

import matplotlib

matplotlib.use("Agg", force=True)

import pandas as pd

from src.aplicacao.relatorio_agentes import (
    COLUNAS_AGENTE,
    ORDEM_AGENTES,
    colunas_do_agente,
    isolar_amostra,
    serie_por_agente,
)
from src.apresentacao.simulador_ao_vivo import SimuladorAoVivo
from src.apresentacao.visualizador_dashboards import VisualizadorDashboards
from src.dados.repositorio import RepositorioDados


def _telemetria_falsa():
    return {
        "visao": {
            "ativos": 7,
            "infracoes_ativas": 1,
            "contagem_tipos": {"Carro": 4, "Moto": 2, "Onibus": 1, "Caminhao": 0},
        },
        "fiscal_tancredo": {
            "fila_total_m": 30.0,
            "ocupacao_pct": 12.5,
            "parados": 3,
            "espera_max_s": 4.0,
            "pressao": 18.0,
        },
        "fiscal_joao_ouro": {
            "fila_semaforo_m": 9.0,
            "ocupacao_pct": 9.0,
            "parados_semaforo": 1,
            "veiculos_alca": 2,
            "espera_max_s": 6.0,
            "pressao": 11.0,
        },
        "coordenador": {
            "intervencoes": 2,
            "regra_ativa": "SMA: onda verde",
            "comparativo": "P1=18.0 vs P2=11.0",
        },
    }


def test_amostra_isola_metricas_de_cada_agente():
    registros = isolar_amostra(_telemetria_falsa(), tempo_s=5, modo_controle="SMA")
    assert [linha["agente"] for linha in registros] == list(ORDEM_AGENTES)

    por_agente = {linha["agente"]: linha for linha in registros}
    assert "infracoes_ativas" in por_agente["visao"]
    assert "pressao" not in por_agente["visao"]
    assert "fila_m" in por_agente["fiscal_tancredo"]
    assert "infracoes_ativas" not in por_agente["fiscal_tancredo"]
    assert "veiculos_alca" in por_agente["fiscal_joao_ouro"]
    assert "veiculos_alca" not in por_agente["fiscal_tancredo"]
    assert por_agente["coordenador"]["pressao_p1"] == 18.0
    assert por_agente["coordenador"]["pressao_p2"] == 11.0
    assert "fila_m" not in por_agente["coordenador"]
    assert por_agente["visao"]["metrica_principal_nome"] == "veiculos_ativos"
    assert por_agente["fiscal_joao_ouro"]["metrica_principal_nome"] == "pressao_p2"

    for agente, linha in por_agente.items():
        assert set(linha) == set(colunas_do_agente(agente))


def test_serie_agrupa_sem_misturar_agentes():
    amostras = isolar_amostra(_telemetria_falsa(), 1, "SMA")
    amostras += isolar_amostra(_telemetria_falsa(), 2, "FIXO")
    grupos = serie_por_agente(amostras)
    assert list(grupos) == list(ORDEM_AGENTES)
    assert [linha["tempo_s"] for linha in grupos["visao"]] == [1, 2]
    assert grupos["coordenador"][1]["modo_controle"] == "FIXO"


def test_repositorio_grava_um_csv_por_agente(tmp_path):
    repo = RepositorioDados(diretorio_base=str(tmp_path))
    for agente in ORDEM_AGENTES:
        df = pd.DataFrame([{"tempo_s": 1, "agente": agente}], columns=["tempo_s", "agente"])
        caminho = repo.salvar_relatorio_agente(agente, df)
        lido = repo.ler_relatorio_agente(agente)
        assert lido is not None
        assert set(lido["agente"].unique()) == {agente}
        assert caminho.endswith(f"relatorio_agente_{agente}.csv")


def test_dashboard_individual_grava_png(tmp_path):
    amostras = []
    for segundo in (1, 2, 3):
        amostras.extend(isolar_amostra(_telemetria_falsa(), segundo, "SMA"))
    repo = RepositorioDados(diretorio_base=str(tmp_path))
    caminho = VisualizadorDashboards(repo).exibir_dashboard_agentes(amostras)
    arquivo = tmp_path / "dashboard_agentes_individuais.png"
    assert arquivo.exists()
    assert arquivo.stat().st_size > 1000
    assert caminho.endswith("dashboard_agentes_individuais.png")


def test_simulador_gera_relatorio_com_um_agente_por_arquivo(tmp_path):
    sim = SimuladorAoVivo(semente=7)
    sim.repositorio = RepositorioDados(diretorio_base=str(tmp_path))
    caminhos = sim.gerar_relatorio_funcionamento(segundos=3, dt=0.5)

    assert set(caminhos) == set(ORDEM_AGENTES) | {"dashboard"}
    for agente in ORDEM_AGENTES:
        df = pd.read_csv(caminhos[agente])
        assert list(df.columns) == list(COLUNAS_AGENTE[agente])
        assert set(df["agente"].unique()) == {agente}
        assert len(df) >= 3
    assert (tmp_path / "dashboard_agentes_individuais.png").stat().st_size > 1000
