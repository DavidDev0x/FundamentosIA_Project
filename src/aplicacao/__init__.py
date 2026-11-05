"""
Camada de Aplicação: Casos de uso e orquestração de serviços.
"""

from .simulador_service import SimuladorService
from .gerador_dados import (
    configurar_semente,
    gerar_dados_sinteticos,
    limpar_dados,
    preprocessar_para_agentes,
    salvar_resultados,
)
from .modelo_baseline import rodar_modelo_baseline

__all__ = [
    "SimuladorService",
    "configurar_semente",
    "gerar_dados_sinteticos",
    "limpar_dados",
    "preprocessar_para_agentes",
    "salvar_resultados",
    "rodar_modelo_baseline",
]

