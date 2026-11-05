"""
Camada de Domínio da Plataforma SMA.
"""

from .entidades import Via, TAMANHOS_VEICULOS, PERFIS_VEICULOS
from .agentes import (
    MensagemFiscal,
    AgenteFiscal,
    AgenteCoordenador,
    AgenteFiscalCruzamento,
    AgenteCoordenadorPreditivo,
)
from .mundo_trafego import MundoTrafego, Veiculo

__all__ = [
    "Via",
    "TAMANHOS_VEICULOS",
    "PERFIS_VEICULOS",
    "MensagemFiscal",
    "AgenteFiscal",
    "AgenteCoordenador",
    "AgenteFiscalCruzamento",
    "AgenteCoordenadorPreditivo",
    "MundoTrafego",
    "Veiculo",
]

