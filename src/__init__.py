"""
Pacote principal da Plataforma de Trânsito Inteligente de Aracaju (SMA + Visão Computacional + SUMO).
"""

__version__ = "2.0.0"

# Importa as camadas oficiais da Arquitetura Limpa
from . import dominio
from . import visao
from . import dados
from . import aplicacao
from . import apresentacao

# Aliases de retrocompatibilidade para o Check-in 2
camada_dominio = dominio
camada_visao = visao
camada_dados = dados
camada_aplicacao = aplicacao
camada_apresentacao = apresentacao

__all__ = [
    "dominio",
    "visao",
    "dados",
    "aplicacao",
    "apresentacao",
    "camada_dominio",
    "camada_visao",
    "camada_dados",
    "camada_aplicacao",
    "camada_apresentacao",
]
