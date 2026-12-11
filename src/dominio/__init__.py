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
    "IDS_AGENTES_PEAS",
    "MATRIZ_PEAS",
    "EspecificacaoPEAS",
    "integrar_peas_na_telemetria",
    "matriz_peas_formal",
    "EntradaDemandaInvalida",
    "aplicar_no_mundo",
    "interpretar_entrada_demanda",
]

