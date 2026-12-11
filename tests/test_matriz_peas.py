"""Testes da matriz PEAS formal dos 4 agentes e da integração com o painel."""

from pathlib import Path

from src.dominio.matriz_peas import (
    IDS_AGENTES_PEAS,
    MATRIZ_PEAS,
    integrar_peas_na_telemetria,
    linha_painel_peas,
    matriz_peas_formal,
    renderizar_matriz_peas_markdown,
    renderizar_matriz_peas_texto,
)
from src.apresentacao.simulador_ao_vivo import SimuladorAoVivo


ROOT = Path(__file__).resolve().parents[1]
CAMPOS_PEAS = ("performance", "environment", "actuators", "sensors")


def test_matriz_formal_cobre_os_quatro_agentes():
    specs = matriz_peas_formal()
    assert [spec.id_agente for spec in specs] == list(IDS_AGENTES_PEAS)
    assert len(specs) == 4
    for spec in specs:
        for campo in CAMPOS_PEAS:
            assert getattr(spec, campo).strip()
        assert spec.nome.strip()
        assert "P:" in linha_painel_peas(spec)
        assert "S:" in linha_painel_peas(spec)


def test_documentacao_markdown_espelha_a_matriz_executada():
    documento = (ROOT / "docs" / "matriz_peas.md").read_text(encoding="utf-8-sig")
    assert documento.strip() == renderizar_matriz_peas_markdown().strip()
    texto = renderizar_matriz_peas_texto()
    for spec in matriz_peas_formal():
        assert spec.nome in documento
        assert spec.performance in documento
        assert spec.id_agente in texto


def test_integracao_recusa_telemetria_incompleta():
    try:
        integrar_peas_na_telemetria({"visao": {}})
    except KeyError as erro:
        assert "fiscal_tancredo" in str(erro)
    else:
        raise AssertionError("A integração deveria exigir os 4 agentes.")


def test_simulador_ao_vivo_usa_a_matriz_peas():
    sim = SimuladorAoVivo(semente=3)
    for id_agente, spec in MATRIZ_PEAS.items():
        estado = sim.telemetria_agentes[id_agente]
        assert estado["papel"] == spec.performance
        assert estado["peas"] == spec.como_dict()
        assert estado["peas_painel"] == linha_painel_peas(spec)

    quadro = sim.renderizar_quadro()
    assert quadro.shape == (sim.altura, sim.largura, 3)
    assert sim.altura == sim.altura_mapa + sim.altura_barramento + 80
