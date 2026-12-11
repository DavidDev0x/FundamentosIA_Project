"""
Camada de Apresentação: Renderização de gráficos comparativos (Matplotlib) e dashboards estatísticos.
"""

import os
from typing import Optional
import matplotlib.pyplot as plt
import pandas as pd

from src.dados.repositorio import RepositorioDados


class VisualizadorDashboards:
    """
    Renderiza os dashboards analíticos do SMA e os comparativos do SUMO.
    """

    def __init__(self, repositorio: Optional[RepositorioDados] = None):
        self.repositorio = repositorio or RepositorioDados()

    def exibir_dashboard(self):
        print("\n=== [Camada de Apresentação] GERANDO DASHBOARDS VISUAIS ===")
        df = self.repositorio.ler_log_coordenador()

        if df is not None and not df.empty:
            cruzamentos = df["Cruzamento"].unique()
            plt.figure(figsize=(10, 5))

            for cruz in cruzamentos:
                dados_cruz = df[df["Cruzamento"] == cruz]
                plt.plot(
                    dados_cruz["Minuto"],
                    dados_cruz["Ocupacao_Real_%"],
                    marker="o",
                    label=cruz.replace("_", " "),
                )
                intervencoes = dados_cruz[
                    dados_cruz["Acao_Preditiva"].str.contains("Gargalo", na=False)
                ]
                if not intervencoes.empty:
                    plt.scatter(
                        intervencoes["Minuto"],
                        intervencoes["Ocupacao_Real_%"],
                        color="red",
                        s=100,
                        zorder=5,
                    )

            plt.axhline(
                y=70, color="r", linestyle="--", alpha=0.5, label="Risco de Gridlock (70%)"
            )
            plt.title("Dinâmica de Fila (Ocupação Física em %)", fontsize=14)
            plt.xlabel("Tempo (Minuto)", fontsize=12)
            plt.ylabel("Ocupação da Via (%)", fontsize=12)
            plt.legend()
            plt.grid(True, linestyle=":", alpha=0.6)

            caminho_grafico = os.path.join(
                self.repositorio.diretorio_base, "dashboard_sma_camadas.png"
            )
            plt.tight_layout()
            plt.savefig(caminho_grafico)
            plt.close()
            print(f"=> Gráfico de Ocupação SMA salvo em: {caminho_grafico}")

        # Gera o comparativo do SUMO (Baseline vs SMA via TraCI)
        df_sumo = self.repositorio.ler_historico_sumo()
        if df_sumo is not None and not df_sumo.empty:
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

            for modo, cor, estilo in [
                ("BASELINE", "red", "--"),
                ("SMA", "green", "-"),
            ]:
                sub = df_sumo[df_sumo["modo"] == modo]
                if not sub.empty:
                    rotulo = (
                        "Semáforo Fixo (Baseline)"
                        if modo == "BASELINE"
                        else "SMA Inteligente (Visão + TraCI)"
                    )
                    ax1.plot(
                        sub["passo_s"],
                        sub["fila_beira_mar_metros"],
                        color=cor,
                        linestyle=estilo,
                        label=rotulo,
                        linewidth=2,
                    )
                    ax2.plot(
                        sub["passo_s"],
                        sub["tempo_espera_acumulado_s"],
                        color=cor,
                        linestyle=estilo,
                        label=rotulo,
                        linewidth=2,
                    )

            ax1.set_title("Comprimento Físico de Fila na Av. Pres. Tancredo Neves", fontsize=12)
            ax1.set_xlabel("Passo de Simulação (Segundos)", fontsize=11)
            ax1.set_ylabel("Fila Física Acumulada (Metros)", fontsize=11)
            ax1.legend()
            ax1.grid(True, linestyle=":", alpha=0.6)

            ax2.set_title("Tempo de Espera Acumulado dos Veículos", fontsize=12)
            ax2.set_xlabel("Passo de Simulação (Segundos)", fontsize=11)
            ax2.set_ylabel("Tempo de Espera Total (Segundos)", fontsize=11)
            ax2.legend()
            ax2.grid(True, linestyle=":", alpha=0.6)

            caminho_comp_png = os.path.join(
                self.repositorio.diretorio_base, "dashboard_sumo_comparativo.png"
            )
            plt.tight_layout()
            plt.savefig(caminho_comp_png)
            plt.close()
            print(f"=> Gráfico Comparativo SUMO (Baseline vs SMA) salvo em: {caminho_comp_png}")

    def exibir_dashboard_agentes(self, amostras) -> str:
        """
        Quatro painéis isolados: visão, fiscal da Tancredo, fiscal da João Ouro
        e coordenador. Cada curva usa só a métrica principal daquele agente.
        """
        from src.aplicacao.relatorio_agentes import ORDEM_AGENTES, ROTULOS_AGENTES, serie_por_agente

        grupos = serie_por_agente(amostras or [])
        fig, eixos = plt.subplots(2, 2, figsize=(12, 8))
        for eixo, agente in zip(eixos.ravel(), ORDEM_AGENTES):
            serie = grupos[agente]
            if serie:
                eixo.plot(
                    [linha["tempo_s"] for linha in serie],
                    [linha["metrica_principal"] for linha in serie],
                    marker="o",
                    linewidth=2,
                )
                eixo.set_ylabel(str(serie[0]["metrica_principal_nome"]))
            else:
                eixo.set_ylabel("sem amostras")
            eixo.set_title(ROTULOS_AGENTES[agente], fontsize=11)
            eixo.set_xlabel("Tempo (s)")
            eixo.grid(True, linestyle=":", alpha=0.6)

        fig.suptitle("Funcionamento individual dos 4 agentes", fontsize=14)
        caminho = os.path.join(
            self.repositorio.diretorio_base, "dashboard_agentes_individuais.png"
        )
        fig.tight_layout()
        fig.savefig(caminho)
        plt.close(fig)
        print(f"=> Dashboard individual dos agentes salvo em: {caminho}")
        return caminho


# Alias para retrocompatibilidade
VisualizadorUI = VisualizadorDashboards

