"""
Camada de Dados / Infraestrutura: Repositório para I/O de CSVs e persistência de métricas.
"""

import os
from pathlib import Path
from typing import List, Optional
import pandas as pd


class RepositorioDados:
    """
    Gerencia a leitura e escrita de logs e resultados tabulares do sistema.
    """

    def __init__(self, diretorio_base: Optional[str] = None):
        if diretorio_base is None:
            raiz_projeto = Path(__file__).resolve().parents[2]
            self.diretorio_base = os.path.join(raiz_projeto, "dados")
        else:
            self.diretorio_base = diretorio_base

        os.makedirs(self.diretorio_base, exist_ok=True)

    def salvar_log_coordenador(self, lista_dicionarios: List[dict]) -> str:
        df_log = pd.DataFrame(lista_dicionarios)
        caminho_salvar = os.path.join(self.diretorio_base, "log_sma_v2_camadas.csv")
        df_log.to_csv(caminho_salvar, index=False)
        return caminho_salvar

    def ler_log_coordenador(self) -> Optional[pd.DataFrame]:
        caminho_ler = os.path.join(self.diretorio_base, "log_sma_v2_camadas.csv")
        if not os.path.exists(caminho_ler):
            return None
        try:
            return pd.read_csv(caminho_ler)
        except Exception:
            return None

    def salvar_historico_sumo(self, df_historico: pd.DataFrame) -> str:
        caminho = os.path.join(self.diretorio_base, "historico_sumo_traci.csv")
        df_historico.to_csv(caminho, index=False)
        return caminho

    def ler_historico_sumo(self) -> Optional[pd.DataFrame]:
        caminho = os.path.join(self.diretorio_base, "historico_sumo_traci.csv")
        if not os.path.exists(caminho):
            return None
        try:
            return pd.read_csv(caminho)
        except Exception:
            return None

    def salvar_comparativo_baseline_sma(self, df_comp: pd.DataFrame) -> str:
        caminho = os.path.join(self.diretorio_base, "comparativo_baseline_vs_sma.csv")
        df_comp.to_csv(caminho, index=False)
        return caminho

    def salvar_telemetria_ao_vivo(self, df_telemetria: pd.DataFrame) -> str:
        caminho = os.path.join(self.diretorio_base, "telemetria_sessao_ao_vivo.csv")
        df_telemetria.to_csv(caminho, index=False)
        return caminho

    def salvar_mensagens_agentes_ao_vivo(self, df_mensagens: pd.DataFrame) -> str:
        caminho = os.path.join(self.diretorio_base, "mensagens_agentes_ao_vivo.csv")
        df_mensagens.to_csv(caminho, index=False)
        return caminho

    def salvar_infracoes_ao_vivo(self, df_infracoes: pd.DataFrame) -> str:
        caminho = os.path.join(self.diretorio_base, "infracoes_detectadas_visao.csv")
        df_infracoes.to_csv(caminho, index=False)
        return caminho

    def salvar_relatorio_agente(self, agente_id: str, df_agente: pd.DataFrame) -> str:
        """Grava o funcionamento de um único agente, sem misturar os demais."""
        caminho = os.path.join(self.diretorio_base, f"relatorio_agente_{agente_id}.csv")
        df_agente.to_csv(caminho, index=False)
        return caminho

    def ler_relatorio_agente(self, agente_id: str) -> Optional[pd.DataFrame]:
        caminho = os.path.join(self.diretorio_base, f"relatorio_agente_{agente_id}.csv")
        if not os.path.exists(caminho):
            return None
        try:
            return pd.read_csv(caminho)
        except Exception:
            return None


# Alias para retrocompatibilidade
RepositorioLog = RepositorioDados

