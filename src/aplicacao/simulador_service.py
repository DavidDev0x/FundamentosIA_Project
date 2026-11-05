"""
Camada de Aplicação: Orquestrador dos casos de uso da plataforma.
Executa o pipeline de Visão Computacional (Tancredo x João Ouro) e Validação Microscópica no Eclipse SUMO.
"""

import os
from pathlib import Path
import random
from typing import Optional
import cv2
import pandas as pd

from src.dominio.agentes import AgenteFiscalCruzamento, AgenteCoordenadorPreditivo
from src.visao.detector_cv import DetectorVisaoComputacional
from src.dados.repositorio import RepositorioDados
from src.dados.sumo_adapter import SumoTrafficAdapter
from src.apresentacao.simulador_ao_vivo import SimuladorAoVivo


class SimuladorService:
    """
    Coordena as etapas da plataforma:
    1. Pipeline de Visão Computacional (OpenCV - Tancredo Neves x João Ouro)
    2. Simulação Microscópica SUMO via TraCI (Baseline vs SMA)
    """

    def __init__(self, repositorio: Optional[RepositorioDados] = None):
        self.repositorio = repositorio or RepositorioDados()
        self.detector_cv = DetectorVisaoComputacional(capacidade_roi_metros=150.0)
        self.sumo_adapter = SumoTrafficAdapter()

    def executar_pipeline_visao_computacional(self) -> str:
        """
        Gera snapshot real do cruzamento Tancredo Neves x João Ouro com detecção
        por visão computacional, bounding boxes, zonas de conflito e telemetria dos agentes.
        """
        print("=== [1/2 Camada de Visão Computacional] CAPTURANDO DETECÇÕES DE ARACAJU (OpenCV) ===")
        sim = SimuladorAoVivo(semente=42)
        # Avança a simulação para povoar as vias com fluxo real
        for _ in range(80):
            sim.passo_simulacao(dt=0.05)

        caminho_frame = os.path.join(
            self.repositorio.diretorio_base, "visao_computacional_aracaju.png"
        )
        frame = sim.renderizar_quadro()
        cv2.imwrite(caminho_frame, frame)
        print(f"=> Frame anotado da Tancredo Neves x João Ouro salvo em: {caminho_frame}")
        return caminho_frame

    def executar_simulacao(self, minutos: int = 15) -> str:
        """
        Simulador analítico em rede para testes e modelos preditivos em grafo.
        """
        print("\n=== [Camada de Aplicação] SIMULADOR MULTIAGENTES EM REDE (GRAFO + PREDIÇÃO) ===")
        random.seed(42)

        no_tancredo = AgenteFiscalCruzamento(
            "Tancredo_Neves", "Av. Pres. Tancredo Neves", "Rua João Ouro", proximo_no=None
        )
        no_joao_ouro = AgenteFiscalCruzamento(
            "Joao_Ouro", "Rua João Ouro", "Alça de Retorno DIA", proximo_no=no_tancredo
        )

        malha = {"Tancredo_Neves": no_tancredo, "Joao_Ouro": no_joao_ouro}
        coordenador = AgenteCoordenadorPreditivo(malha)

        for minuto in range(1, minutos + 1):
            fracao_infratores = random.uniform(0.1, 0.4)
            demanda_chegando = random.uniform(80, 180)
            no_tancredo.principal.demanda_futura_metros += demanda_chegando

            for no in malha.values():
                no.transversal.fila_metros += random.uniform(15, 60)

            coordenador.intervir_e_prever(minuto, fracao_infratores)

            for no in malha.values():
                no.principal.fila_metros += no.principal.demanda_futura_metros
                no.principal.demanda_futura_metros = 0.0
                no.simular_escoamento(fracao_infratores)

        caminho_salvo = self.repositorio.salvar_log_coordenador(coordenador.log_acoes)
        print(f"=> Log do Coordenador Preditivo salvo em: {caminho_salvo}")
        return caminho_salvo

    def executar_comparativo_sumo(self, usar_gui: bool = False, passos: int = 240, delay_ms: int = 70):
        print("\n=== [2/2 Integração Eclipse SUMO + TraCI] SEMÁFORO FIXO vs SMA INTELIGENTE ===")
        df_base = self.sumo_adapter.executar_simulacao_sumo(
            modo="baseline", usar_gui=False, passos=passos
        )
        df_sma = self.sumo_adapter.executar_simulacao_sumo(
            modo="sma", usar_gui=usar_gui, passos=passos, delay_ms=delay_ms
        )

        df_total = pd.concat([df_base, df_sma], ignore_index=True)
        self.repositorio.salvar_historico_sumo(df_total)

        resumo = pd.DataFrame(
            [
                {
                    "Cenario_SUMO": "Baseline (Semaforo Fixo 25s/25s)",
                    "Fila_Media_Principal_m": round(df_base["fila_beira_mar_metros"].mean(), 1),
                    "Fila_Maxima_Total_m": round(df_base["fila_total_metros"].max(), 1),
                    "Media_Veiculos_Parados": round(df_base["veiculos_parados"].mean(), 1),
                    "Espera_Media_s": round(df_base["tempo_espera_acumulado_s"].mean(), 1),
                },
                {
                    "Cenario_SUMO": "SMA Inteligente (Visao + TraCI)",
                    "Fila_Media_Principal_m": round(df_sma["fila_beira_mar_metros"].mean(), 1),
                    "Fila_Maxima_Total_m": round(df_sma["fila_total_metros"].max(), 1),
                    "Media_Veiculos_Parados": round(df_sma["veiculos_parados"].mean(), 1),
                    "Espera_Media_s": round(df_sma["tempo_espera_acumulado_s"].mean(), 1),
                },
            ]
        )

        print("\n[RESULTADO REAL EXTRAÍDO DO SIMULADOR SUMO (Av. Pres. Tancredo Neves x R. João Ouro)]")
        print(resumo.to_string(index=False))

        caminho_comp = self.repositorio.salvar_comparativo_baseline_sma(resumo)
        print(f"\n=> Histórico TraCI salvo em: {os.path.join(self.repositorio.diretorio_base, 'historico_sumo_traci.csv')}")
        print(f"=> Resumo Comparativo salvo em: {caminho_comp}")

    def executar_pipeline_completo(self, usar_gui: bool = False, passos: int = 240, delay_ms: int = 70):
        self.executar_pipeline_visao_computacional()
        self.executar_comparativo_sumo(usar_gui=usar_gui, passos=passos, delay_ms=delay_ms)
