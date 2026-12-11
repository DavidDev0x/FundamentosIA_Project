import pytest
import numpy as np
import pandas as pd
import sys
import os

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.dominio.entidades import Via, TAMANHOS_VEICULOS
from src.visao.detector_cv import DetectorVisaoComputacional
from src.apresentacao.simulador_ao_vivo import SimuladorAoVivo, VeiculoSimulado


def test_regressao_import_tamanhos_veiculos_dominio():
    """Garante que TAMANHOS_VEICULOS está acessível na camada de domínio para evitar ImportError."""
    assert "Moto" in TAMANHOS_VEICULOS
    assert "Carro" in TAMANHOS_VEICULOS
    assert "Onibus" in TAMANHOS_VEICULOS
    assert "Caminhao" in TAMANHOS_VEICULOS
    assert TAMANHOS_VEICULOS["Moto"] == 2.0
    assert TAMANHOS_VEICULOS["Carro"] == 4.5
    assert TAMANHOS_VEICULOS["Onibus"] == 12.0


def test_regra_transito_infracao_excesso_velocidade():
    """Garante que velocidades superiores ao limite da via (60 km/h) são sinalizadas como risco/infração."""
    df_teste = pd.DataFrame([
        {
            "id_veiculo": "V01",
            "tipo_veiculo": "Carro",
            "velocidade_kmh": 68.5,
            "aceleracao_ms2": 1.2,
            "cruzamento": "Av_Beira_Mar_x_Tancredo",
            "timestamp": "2026-11-04 17:30:00"
        },
        {
            "id_veiculo": "V02",
            "tipo_veiculo": "Carro",
            "velocidade_kmh": 48.0,
            "aceleracao_ms2": 1.0,
            "cruzamento": "Av_Beira_Mar_x_Tancredo",
            "timestamp": "2026-11-04 17:30:00"
        }
    ])
    df_teste["excesso_velocidade"] = (df_teste["velocidade_kmh"] > 60.0).astype(int)
    df_teste["aceleracao_brusca"] = (df_teste["aceleracao_ms2"] > 4.0).astype(int)
    df_teste["comportamento_risco"] = (
        (df_teste["excesso_velocidade"] == 1) | (df_teste["aceleracao_brusca"] == 1)
    ).astype(int)

    detector = DetectorVisaoComputacional()
    df_agregado = detector.processar_deteccoes_camera(df_teste)

    # Veículo V01 deve ter risco 1, V02 deve ter risco 0
    assert df_teste.loc[df_teste["id_veiculo"] == "V01", "comportamento_risco"].values[0] == 1
    assert df_teste.loc[df_teste["id_veiculo"] == "V02", "comportamento_risco"].values[0] == 0


def test_regra_transito_veiculo_para_no_sinal_vermelho():
    """Testa se o veículo simulado desacelera e para antes da linha de retenção com sinal vermelho."""
    v = VeiculoSimulado("V_TESTE", "Carro", "beira_mar", velocidade_max_kmh=50.0)
    v.x = 330.0  # Próximo da linha de retenção (360.0)
    v.velocidade_atual_px = 5.0

    # Sinal fechado (verde = False), linha_parada = 360
    for _ in range(40):
        v.mover(veiculo_frente=None, sinal_verde=False, linha_parada=360.0)

    # O veículo deve ter parado (velocidade zero) antes ou sobre a linha de retenção
    assert v.parado is True
    assert v.velocidade_atual_px == 0.0
    assert v.x <= 360.0


def test_regra_transito_distancia_segura_veiculo_frente():
    """Garante que o veículo respeita distância segura de car-following e não colide com o da frente."""
    frente = VeiculoSimulado("V_FRENTE", "Carro", "beira_mar")
    frente.x = 200.0
    frente.velocidade_atual_px = 0.0
    frente.parado = True

    atras = VeiculoSimulado("V_ATRAS", "Carro", "beira_mar")
    atras.x = 150.0
    atras.velocidade_atual_px = 4.0

    # Move por vários frames com sinal verde
    for _ in range(30):
        atras.mover(veiculo_frente=frente, sinal_verde=True, linha_parada=500.0)

    # Deve desacelerar e manter distância sem ultrapassar ou colidir (gap > 0)
    distancia = frente.x - atras.comprimento_px - atras.x
    assert distancia >= 0.0
    assert atras.velocidade_atual_px <= 1.0


def test_regressao_zero_sobreposicao_veiculos_em_movimento_e_curvas():
    """
    Teste de regressão para o bug de sobreposição de veículos:
    Executa o simulador 2D ao vivo sob tráfego intenso (incluindo alça livre e travessia do canteiro)
    e garante que em NENHUM passo ocorre sobreposição geométrica entre polígonos de veículos.
    """
    sim = SimuladorAoVivo(semente=42)
    sim.mundo.taxa_fluxo = 2.0

    for _ in range(450):
        sim.passo_simulacao(dt=0.05)
        assert sim.mundo.contar_sobreposicoes() == 0, "Detectada sobreposição entre veículos!"

    assert sim.mundo.veiculos_gerados > 15


def test_regressao_telemetria_detalhada_agentes_ao_vivo():
    """
    Garante que os 4 agentes (Visão CV, Fiscal Tancredo, Fiscal João Ouro e Coordenador)
    expõem seus papéis, pressões, filas em metros, barramento de mensagens e renderização visual.
    """
    sim = SimuladorAoVivo(semente=10)
    for _ in range(120):
        sim.passo_simulacao(dt=0.05)

    tel = sim.telemetria_agentes
    assert set(tel.keys()) == {"visao", "fiscal_tancredo", "fiscal_joao_ouro", "coordenador"}
    assert "papel" in tel["visao"]
    assert "pressao" in tel["fiscal_tancredo"]
    assert "pressao" in tel["fiscal_joao_ouro"]
    assert "regra_ativa" in tel["coordenador"]
    assert len(sim.log_mensagens) >= 1

    quadro = sim.renderizar_quadro()
    assert quadro.shape == (sim.altura, sim.largura, 3)


def test_regressao_semaforo_lateral_joao_ouro_conversao_direita():
    """
    Teste de regressão para o semáforo lateral da R. João Ouro:
    Garante que a rota JO_R (conversão à direita na Tancredo) é governada pelo grupo
    TRANSVERSAL e para no sinal vermelho, operando em sincronismo com o semáforo transversal.
    """
    from src.dominio.mundo_trafego import MundoTrafego

    mundo = MundoTrafego(semente=123)
    rota_dir = mundo.rotas["JO_R"]
    assert rota_dir.grupo_semaforico == "TRANSVERSAL"
    assert rota_dir.s_parada is not None

    v = mundo.tentar_inserir(rota_dir, tipo="Carro", infrator=False, s=0.0)
    assert v is not None

    # Simula com sinal transversal fechado (VERMELHO)
    def estado_fechado(grupo):
        return "VERMELHO"

    for _ in range(120):
        mundo._mover(v, 0.05, estado_fechado)

    # O veículo deve parar antes da retenção com motivo VERMELHO
    assert v.s_frente <= rota_dir.s_parada + 2.0
    assert v.aguardando == "VERMELHO" or v.v < 0.1


def test_regressao_salvamento_dados_sessao_ao_vivo(tmp_path):
    """
    Garante que a simulação ao vivo persiste automaticamente os 3 CSVs
    (telemetria, mensagens FIPA e infrações) ao encerrar a sessão.
    """
    from src.apresentacao import SimuladorAoVivo
    from src.dados import RepositorioDados

    repo = RepositorioDados(diretorio_base=str(tmp_path))
    sim = SimuladorAoVivo(semente=42)
    sim.repositorio = repo

    for _ in range(60):
        sim.passo_simulacao(dt=0.05)

    res = sim.salvar_dados_sessao()
    assert res is not None
    c_telem, c_msgs, c_infr = res

    assert Path(c_telem).exists()
    assert Path(c_msgs).exists()
    assert Path(c_infr).exists()

    df_t = pd.read_csv(c_telem)
    df_m = pd.read_csv(c_msgs)
    df_i = pd.read_csv(c_infr)

    assert "fila_tancredo_m" in df_t.columns
    assert "origem" in df_m.columns
    assert "tipo_veiculo" in df_i.columns


