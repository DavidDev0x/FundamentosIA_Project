"""
Testes de integridade da Arquitetura Limpa e separação de camadas.
"""

import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_camada_dominio_independente():
    """Garante que a camada de domínio é pura e não depende de infraestrutura externa."""
    from src.dominio import (
        Via,
        TAMANHOS_VEICULOS,
        AgenteFiscal,
        AgenteCoordenador,
        AgenteFiscalCruzamento,
        AgenteCoordenadorPreditivo,
        MundoTrafego,
    )

    via = Via("Av_Tancredo", capacidade_metros=250)
    assert via.capacidade_metros == 250.0
    assert via.ocupacao_percentual == 0.0

    via.fila_metros = 125.0
    assert via.ocupacao_percentual == 50.0

    coordenador = AgenteCoordenador(peso_volume=1.5, peso_risco=3.0)
    fiscal = AgenteFiscal("Ponto_1")
    msg = fiscal.criar_mensagem({
        "minuto": "2026-11-04 18:00:00",
        "volume_veiculos": 10,
        "velocidade_media": 45.0,
        "veiculos_risco": 2,
    })
    coordenador.receber(msg)
    assert coordenador.calcular_pressao(msg) == 21.0
    assert coordenador.priorizar_cruzamento() == "Ponto_1"


def test_camada_visao_deteccao():
    """Valida a camada de visão computacional."""
    from src.visao import DetectorVisaoComputacional

    detector = DetectorVisaoComputacional(capacidade_roi_metros=200.0)
    tipo, metros = detector.classificar_porte_por_comprimento(4.4)
    assert tipo == "Carro"
    assert metros == 4.5


def test_camada_dados_repositorio(tmp_path):
    """Valida a persistência e repositório de dados."""
    from src.dados import RepositorioDados

    repo = RepositorioDados(diretorio_base=str(tmp_path))
    caminho = repo.salvar_log_coordenador([{"Minuto": 1, "Cruzamento": "Tancredo", "Ocupacao_Real_%": 45.0}])
    assert Path(caminho).exists()

    df = repo.ler_log_coordenador()
    assert df is not None
    assert len(df) == 1
    assert df["Cruzamento"].iloc[0] == "Tancredo"


def test_camada_aplicacao_simulador_service(tmp_path):
    """Valida o orquestrador de aplicação."""
    from src.dados import RepositorioDados
    from src.aplicacao import SimuladorService

    repo = RepositorioDados(diretorio_base=str(tmp_path))
    service = SimuladorService(repositorio=repo)
    service.executar_simulacao(minutos=3)

    log_salvo = repo.ler_log_coordenador()
    assert log_salvo is not None
    assert len(log_salvo) >= 3


def test_camada_apresentacao_renderizacao():
    """Valida a camada de apresentação ao vivo sem erros de importação."""
    from src.apresentacao import SimuladorAoVivo, VisualizadorDashboards

    sim = SimuladorAoVivo(semente=123)
    quadro = sim.renderizar_quadro()
    assert quadro is not None
    assert quadro.shape[0] > 600
    assert quadro.shape[1] > 900

