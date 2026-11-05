import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.aplicacao.gerador_dados import gerar_dados_sinteticos, limpar_dados
from src.visao.detector_cv import DetectorVisaoComputacional
from src.dados.sumo_adapter import SumoTrafficAdapter


def test_detector_visao_computacional_opencv(tmp_path):
    detector = DetectorVisaoComputacional(capacidade_roi_metros=150.0)
    tipo, metros = detector.classificar_porte_por_comprimento(11.8)
    assert tipo == "Onibus"
    assert metros == 12.0

    df_bruto = gerar_dados_sinteticos(num_veiculos=40, semente=42)
    df_limpo = limpar_dados(df_bruto)
    df_limpo["excesso_velocidade"] = (df_limpo["velocidade_kmh"] > 60.0).astype(int)
    df_limpo["aceleracao_brusca"] = (df_limpo["aceleracao_ms2"] > 4.0).astype(int)
    df_limpo["comportamento_risco"] = (
        (df_limpo["excesso_velocidade"] == 1) | (df_limpo["aceleracao_brusca"] == 1)
    ).astype(int)

    agregado = detector.processar_deteccoes_camera(df_limpo)
    assert "tamanho_total_metros" in agregado.columns
    assert (agregado["tamanho_total_metros"] > 0).all()

    caminho_img = str(tmp_path / "teste_frame_cv.png")
    salvo = detector.renderizar_frame_deteccao_opencv(df_limpo, caminho_img)
    assert salvo is not None
    assert os.path.exists(caminho_img)


def test_simulacao_sumo_traci_reduz_fila_comparado_ao_baseline():
    adapter = SumoTrafficAdapter()
    assert adapter.garantir_rede_compilada()

    df_base = adapter.executar_simulacao_sumo(modo="baseline", usar_gui=False, passos=120)
    df_sma = adapter.executar_simulacao_sumo(modo="sma", usar_gui=False, passos=120)

    assert len(df_base) == 120
    assert len(df_sma) == 120
    assert df_sma["fila_beira_mar_metros"].mean() < df_base["fila_beira_mar_metros"].mean()
