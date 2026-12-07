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
from .entrada_demanda import EntradaDemandaInvalida, aplicar_no_mundo, interpretar_entrada_demanda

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
    "EntradaDemandaInvalida",
    "aplicar_no_mundo",
    "interpretar_entrada_demanda",
]

