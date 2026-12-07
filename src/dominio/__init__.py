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
from .matriz_peas import (
    IDS_AGENTES_PEAS,
    MATRIZ_PEAS,
    EspecificacaoPEAS,
    integrar_peas_na_telemetria,
    matriz_peas_formal,
)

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
    "IDS_AGENTES_PEAS",
    "MATRIZ_PEAS",
    "EspecificacaoPEAS",
    "integrar_peas_na_telemetria",
    "matriz_peas_formal",
]

