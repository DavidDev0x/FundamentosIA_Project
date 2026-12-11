"""
Camada de Dados e Infraestrutura (SUMO / TraCI / Repositório).
"""

from .repositorio import RepositorioDados, RepositorioLog
from .sumo_adapter import SumoTrafficAdapter

__all__ = ["RepositorioDados", "RepositorioLog", "SumoTrafficAdapter"]

