"""Testes do campo de quantidade de veículos e da taxa de demanda."""

import pytest

from src.dominio.entrada_demanda import (
    QUANTIDADE_MAX,
    EntradaDemandaInvalida,
    aplicar_no_mundo,
    interpretar_entrada_demanda,
)
from src.dominio.mundo_trafego import MundoTrafego
from src.apresentacao.simulador_ao_vivo import SimuladorAoVivo


def test_inteiro_e_sufixo_v_definem_quantidade_exata():
    assert interpretar_entrada_demanda("40") == {
        "modo": "quantidade",
        "quantidade_veiculos": 40,
    }
    assert interpretar_entrada_demanda("40v")["quantidade_veiculos"] == 40
    assert interpretar_entrada_demanda("v=12")["quantidade_veiculos"] == 12
    assert interpretar_entrada_demanda(" 0 V ")["quantidade_veiculos"] == 0


def test_decimal_e_sufixo_x_definem_taxa():
    assert interpretar_entrada_demanda("1.5x")["taxa_fluxo"] == 1.5
    assert interpretar_entrada_demanda("1,25")["taxa_fluxo"] == 1.25
    assert interpretar_entrada_demanda("t=0.8")["taxa_fluxo"] == 0.8
    assert interpretar_entrada_demanda("2x")["modo"] == "taxa"


def test_rejeita_texto_vazio_fora_da_faixa_e_ambiguo():
    for texto in ("", "   ", "abc", "40veiculos", "200v", "9x", "0.05"):
        with pytest.raises(EntradaDemandaInvalida):
            interpretar_entrada_demanda(texto)
    assert interpretar_entrada_demanda(str(QUANTIDADE_MAX))["quantidade_veiculos"] == QUANTIDADE_MAX


def test_entrada_invalida_nao_altera_o_mundo():
    mundo = MundoTrafego(semente=1, taxa_fluxo=1.0)
    with pytest.raises(EntradaDemandaInvalida):
        aplicar_no_mundo(mundo, "abc")
    assert mundo.taxa_fluxo == 1.0
    assert mundo.quantidade_alvo is None


def test_quantidade_zero_nao_gera_veiculos():
    mundo = MundoTrafego(semente=3, taxa_fluxo=2.0)
    aplicar_no_mundo(mundo, "0v")
    for _ in range(40):
        mundo.passo(0.2, lambda grupo: "VERDE")
    assert mundo.veiculos == []
    assert mundo.veiculos_gerados == 0


def test_mundo_nunca_ultrapassa_a_quantidade_pedida():
    mundo = MundoTrafego(semente=5, taxa_fluxo=2.0)
    aplicar_no_mundo(mundo, "4v")
    assert mundo.quantidade_alvo == 4
    for _ in range(180):
        mundo.passo(0.1, lambda grupo: "VERDE")
        assert len(mundo.veiculos) <= 4
    assert mundo.veiculos_gerados >= 4


def test_taxa_substitui_a_quantidade():
    mundo = MundoTrafego(semente=1)
    aplicar_no_mundo(mundo, "10v")
    aplicar_no_mundo(mundo, "1.5x")
    assert mundo.quantidade_alvo is None
    assert mundo.taxa_fluxo == 1.5


def test_campo_do_simulador_aceita_digitacao_e_enter():
    sim = SimuladorAoVivo(semente=2)
    assert sim.processar_tecla_demanda(ord("i")) is True
    assert sim.editando_demanda
    for caractere in "20v":
        assert sim.processar_tecla_demanda(ord(caractere)) is True
    assert sim.buffer_demanda == "20v"
    assert sim.processar_tecla_demanda(ord("q")) is True
    assert sim.editando_demanda
    assert sim.processar_tecla_demanda(13) is True
    assert sim.editando_demanda is False
    assert sim.mundo.quantidade_alvo == 20

    mensagem = sim.aplicar_texto_demanda("1.25x")
    assert "1.25" in mensagem
    assert sim.mundo.quantidade_alvo is None
    assert sim.mundo.taxa_fluxo == 1.25


def test_campo_mantem_o_texto_quando_a_entrada_e_invalida():
    sim = SimuladorAoVivo(semente=2)
    sim.processar_tecla_demanda(ord("I"))
    for caractere in "9x":
        sim.processar_tecla_demanda(ord(caractere))
    sim.processar_tecla_demanda(13)
    assert sim.editando_demanda is True
    assert sim.erro_demanda
    assert sim.mundo.quantidade_alvo is None
    assert sim.mundo.taxa_fluxo == 1.0
    assert "9x" in sim._texto_campo_demanda() or sim.erro_demanda in sim._texto_campo_demanda()
