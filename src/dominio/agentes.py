"""
Camada de Domínio: Agentes Inteligentes do Sistema Multiagentes (SMA).
Contém os Fiscais Locais e o Coordenador Preditivo.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional
from .entidades import Via


@dataclass
class MensagemFiscal:
    """Mensagem transmitida pelo Agente Fiscal ao Coordenador."""
    cruzamento: str
    minuto: str
    volume_veiculos: int
    velocidade_media: float
    veiculos_risco: int


class AgenteFiscal:
    """Representa um ponto local de fiscalização/monitoramento (Check-in 2 baseline)."""

    def __init__(self, cruzamento: str):
        self.cruzamento = cruzamento

    def criar_mensagem(self, linha: dict) -> MensagemFiscal:
        return MensagemFiscal(
            cruzamento=self.cruzamento,
            minuto=str(linha["minuto"]),
            volume_veiculos=int(linha["volume_veiculos"]),
            velocidade_media=float(linha["velocidade_media"]),
            veiculos_risco=int(linha.get("veiculos_risco", 0)),
        )


class AgenteCoordenador:
    """Recebe mensagens dos fiscais e prioriza o ponto com maior pressão."""

    def __init__(self, peso_volume: float = 1.0, peso_risco: float = 2.0):
        self.mensagens: List[MensagemFiscal] = []
        self.peso_volume = peso_volume
        self.peso_risco = peso_risco

    def receber(self, mensagem: MensagemFiscal):
        self.mensagens.append(mensagem)

    def calcular_pressao(self, mensagem: MensagemFiscal) -> float:
        return (
            mensagem.volume_veiculos * self.peso_volume
            + mensagem.veiculos_risco * self.peso_risco
        )

    def ranking_prioridade(self) -> List[MensagemFiscal]:
        return sorted(
            self.mensagens,
            key=lambda msg: (
                self.calcular_pressao(msg),
                msg.volume_veiculos,
                msg.veiculos_risco,
            ),
            reverse=True,
        )

    def priorizar_cruzamento(self) -> Optional[str]:
        ranking = self.ranking_prioridade()
        return ranking[0].cruzamento if ranking else None


class AgenteFiscalCruzamento:
    """
    Agente Fiscal de Nó Semafórico: monitora a via principal e transversal,
    gerencia os tempos de verde locais e propaga demanda a jusante no grafo.
    """

    def __init__(
        self,
        id_nome: str,
        nome_principal: str,
        nome_transversal: str,
        proximo_no: Optional["AgenteFiscalCruzamento"] = None,
        capacidade_principal: float = 300.0,
        capacidade_transversal: float = 150.0,
    ):
        self.id_nome = id_nome
        self.principal = Via(nome_principal, capacidade_metros=capacidade_principal)
        self.transversal = Via(nome_transversal, capacidade_metros=capacidade_transversal)
        self.proximo_no = proximo_no
        self.ciclo_total = 60
        self.verde_principal = 30

    def obter_verde_transversal(self) -> int:
        return self.ciclo_total - self.verde_principal

    def simular_escoamento(self, fracao_agressivos_infratores: float):
        fator_eficiencia = 0.7 if fracao_agressivos_infratores > 0.3 else 1.0
        taxa_escoamento_m_s = 5.0 * fator_eficiencia

        capacidade_liberada_prin = self.verde_principal * taxa_escoamento_m_s
        metros_escoados = min(self.principal.fila_metros, capacidade_liberada_prin)
        self.principal.fila_metros -= metros_escoados

        capacidade_liberada_trans = self.obter_verde_transversal() * taxa_escoamento_m_s
        self.transversal.fila_metros = max(0.0, self.transversal.fila_metros - capacidade_liberada_trans)

        if self.proximo_no:
            self.proximo_no.principal.demanda_futura_metros += metros_escoados


class AgenteCoordenadorPreditivo:
    """
    Serviço de Domínio que orquestra a malha de cruzamentos interligados em grafo.
    Antecipa gargalos somando a fila real à demanda futura em trânsito.
    """

    def __init__(self, malha: Dict[str, AgenteFiscalCruzamento]):
        self.malha = malha
        self.log_acoes: List[dict] = []

    def intervir_e_prever(self, minuto: int, fracao_infratores: float):
        for nome_cruz, agente in self.malha.items():
            fila_prevista = agente.principal.fila_metros + agente.principal.demanda_futura_metros
            ocupacao_prevista_prin = (fila_prevista / agente.principal.capacidade_metros) * 100.0

            margem_risco = 10 if fracao_infratores > 0.25 else 0
            acao = "Manteve Ciclo"

            if (ocupacao_prevista_prin + margem_risco) > 70:
                agente.verde_principal = min(50, agente.verde_principal + 10)
                acao = (
                    f"Predição de Gargalo! Verde Principal={agente.verde_principal}s / "
                    f"Transversal={agente.obter_verde_transversal()}s"
                )
            elif ocupacao_prevista_prin < 30 and agente.transversal.fila_metros > 50:
                agente.verde_principal = max(10, agente.verde_principal - 10)
                acao = (
                    f"Alívio Transversal. Verde Principal={agente.verde_principal}s / "
                    f"Transversal={agente.obter_verde_transversal()}s"
                )

            self.log_acoes.append({
                "Minuto": minuto,
                "Cruzamento": nome_cruz,
                "Ocupacao_Real_%": round(agente.principal.ocupacao_percentual, 1),
                "Ocupacao_Prevista_%": round(ocupacao_prevista_prin, 1),
                "Acao_Preditiva": acao,
            })

