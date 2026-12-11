"""
Simulador de Trânsito em Tempo Real com Visão Computacional e Sistema Multiagentes (SMA)
Malha Real de Aracaju/SE: Av. Pres. Tancredo Neves x R. João Ouro
- Geometria fiel com 3 faixas por sentido na Tancredo Neves, Canteiro Central com abertura
  semaforizada e Ilha Triangular de Canalização (alça livre com "Dê a preferência").
- Física sem sobreposição de veículos (SAT de polígonos orientados + ray-cast longitudinal).
- Painel detalhado em tempo real da função, leitura, cálculo e decisão de cada Agente.
"""

from collections import deque
import math
import os
import random
import sys
import time
import cv2
import numpy as np

DIRETORIO_RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if DIRETORIO_RAIZ not in sys.path:
    sys.path.insert(0, DIRETORIO_RAIZ)

try:
    from src.dominio.entidades import TAMANHOS_VEICULOS
    from src.dominio.mundo_trafego import (
        ABERTURA_CANTEIRO_X,
        ALTURA_MAPA,
        CANTEIRO_Y,
        JO_ALCA_X,
        JO_CRUZAMENTO_X,
        JOAO_OURO_X,
        LARGURA_MAPA,
        LINHA_PREFERENCIA_ALCA_Y,
        LINHA_RETENCAO_JO_Y,
        LINHA_RETENCAO_NW_X,
        LINHA_RETENCAO_SE_X,
        MOTIVOS_ESPERA,
        NW_FAIXAS_Y,
        PISTA_NW_Y,
        PISTA_SE_Y,
        PX_POR_METRO,
        SE_FAIXAS_Y,
        ZONA_CONVERSAO,
        ZONA_CRUZAMENTO,
        MundoTrafego,
    )
except ImportError:
    from src.camada_dominio.entidades import TAMANHOS_VEICULOS
    from src.camada_dominio.mundo_trafego import (
        ABERTURA_CANTEIRO_X,
        ALTURA_MAPA,
        CANTEIRO_Y,
        JO_ALCA_X,
        JO_CRUZAMENTO_X,
        JOAO_OURO_X,
        LARGURA_MAPA,
        LINHA_PREFERENCIA_ALCA_Y,
        LINHA_RETENCAO_JO_Y,
        LINHA_RETENCAO_NW_X,
        LINHA_RETENCAO_SE_X,
        MOTIVOS_ESPERA,
        NW_FAIXAS_Y,
        PISTA_NW_Y,
        PISTA_SE_Y,
        PX_POR_METRO,
        SE_FAIXAS_Y,
        ZONA_CONVERSAO,
        ZONA_CRUZAMENTO,
        MundoTrafego,
    )

# Regiões de Interesse (ROIs) monitoradas pelas câmeras e Agentes Fiscais
ROI_TANCREDO_SE = (40, PISTA_SE_Y[0] + 2, int(LINHA_RETENCAO_SE_X), PISTA_SE_Y[1] - 2)
ROI_TANCREDO_NW = (int(LINHA_RETENCAO_NW_X), PISTA_NW_Y[0] + 2, LARGURA_MAPA - 40, PISTA_NW_Y[1] - 2)
ROI_JOAO_OURO = (JOAO_OURO_X[0] + 2, int(LINHA_RETENCAO_JO_Y), JOAO_OURO_X[1] - 2, ALTURA_MAPA - 18)


class VeiculoSimulado:
    """
    Entidade simplificada de compatibilidade com testes unitários legados de car-following 1D.
    Para o simulador 2D ao vivo, utiliza-se `MundoTrafego` e `Veiculo` de `mundo_trafego.py`.
    """

    def __init__(self, id_veic, tipo, via_origem="tancredo", velocidade_max_kmh=50.0):
        self.id_veic = id_veic
        self.tipo = tipo
        if via_origem == "beira_mar":
            via_origem = "tancredo"
        self.via_origem = via_origem
        self.comprimento_m = TAMANHOS_VEICULOS.get(tipo, 4.5)
        self.comprimento_px = int(self.comprimento_m * 6.5)
        self.largura_px = 22
        self.velocidade_max_kmh = velocidade_max_kmh
        self.tem_risco = random.random() < 0.15
        if self.tem_risco:
            self.velocidade_max_kmh = random.uniform(65.0, 80.0)
        self.velocidade_alvo_px = (self.velocidade_max_kmh / 3.6) * (6.5 / 30.0) * 4.5
        self.velocidade_atual_px = self.velocidade_alvo_px
        self.parado = False
        self.tempo_espera = 0
        self.x = 0.0
        self.y = 0.0
        self.faixa = 0

    def mover(self, veiculo_frente, sinal_verde, linha_parada):
        distancia_frente = 9999.0
        if veiculo_frente is not None:
            if self.via_origem == "tancredo":
                distancia_frente = veiculo_frente.x - self.comprimento_px - self.x
            else:
                distancia_frente = veiculo_frente.y - self.comprimento_px - self.y

        dist_sinal = 9999.0
        pos_atual = self.x if self.via_origem == "tancredo" else self.y
        if pos_atual < linha_parada:
            dist_sinal = linha_parada - pos_atual

        gap_minimo = 10.0
        distancia_necessaria_frenagem = max(
            30.0, (self.velocidade_atual_px ** 2) / 0.8 + gap_minimo
        )
        deve_parar_sinal = (not sinal_verde) and (0 < dist_sinal < distancia_necessaria_frenagem)
        deve_parar_carro = distancia_frente < distancia_necessaria_frenagem

        if deve_parar_sinal or deve_parar_carro:
            self.velocidade_atual_px = max(0.0, self.velocidade_atual_px - 0.6)
            if distancia_frente < gap_minimo or dist_sinal < 4:
                self.velocidade_atual_px = 0.0
            if self.velocidade_atual_px < 0.1:
                self.velocidade_atual_px = 0.0
                self.parado = True
                self.tempo_espera += 1
        else:
            self.parado = False
            self.velocidade_atual_px = min(
                self.velocidade_alvo_px, self.velocidade_atual_px + 0.25
            )

        deslocamento = self.velocidade_atual_px
        if veiculo_frente is not None:
            max_deslocamento = max(0.0, distancia_frente - gap_minimo)
            deslocamento = min(deslocamento, max_deslocamento)
        if not sinal_verde and pos_atual < linha_parada:
            max_deslocamento_sinal = max(0.0, linha_parada - pos_atual)
            deslocamento = min(deslocamento, max_deslocamento_sinal)

        if self.via_origem == "tancredo":
            self.x += deslocamento
        else:
            self.y += deslocamento

    @property
    def velocidade_kmh(self):
        return (self.velocidade_atual_px / 4.5 / (6.5 / 30.0)) * 3.6


class SimuladorAoVivo:
    """
    Centro de Controle ao Vivo (OpenCV):
    Combina o modelo físico sem sobreposição (`MundoTrafego`) com a telemetria detalhada
    de cada Agente do Sistema Multiagentes (Visão CV, Fiscal Tancredo, Fiscal João Ouro e Coordenador).
    """

    def __init__(self, semente=42):
        self.largura_mapa = LARGURA_MAPA      # 960 px
        self.altura_mapa = ALTURA_MAPA        # 640 px
        self.altura_barramento = 130          # Barra inferior de mensagens entre agentes
        self.largura_painel = 420             # Painel lateral direito dos agentes
        self.largura = self.largura_mapa + self.largura_painel   # 1380 px
        # +80 px para a linha PEAS de cada um dos 4 cartões
        self.altura = self.altura_mapa + self.altura_barramento + 80

        self.mundo = MundoTrafego(semente=semente, taxa_fluxo=1.0)

        # Controle semafórico com fase AMARELA de segurança
        self.modo_controle = "SMA"            # "SMA" ou "FIXO"
        self.grupo_verde = "PRINCIPAL"        # "PRINCIPAL" (Tancredo) ou "TRANSVERSAL" (João Ouro)
        self.em_amarelo = False
        self.proximo_grupo_verde = "TRANSVERSAL"
        self.tempo_fase = 0.0
        self.duracao_amarelo = 3.0
        self.verde_min_tancredo = 10.0
        self.verde_max_tancredo = 34.0
        self.verde_min_joao_ouro = 6.0
        self.verde_max_joao_ouro = 15.0
        self.ciclo_fixo_s = 18.0

        self.pausado = False
        self.editando_demanda = False
        self.buffer_demanda = ""
        self.erro_demanda = ""
        self.ultimo_veiculo_detectado = "Aguardando leituras..."
        self.infracoes_vistas = set()
        self.total_infracoes = 0

        # Persistência da sessão ao vivo (Clean Architecture: Repositório)
        from src.dados.repositorio import RepositorioDados
        self.repositorio = RepositorioDados()
        self.historico_telemetria = []
        self.historico_agentes = []
        self.historico_mensagens = []
        self.historico_infracoes = []
        self._ultimo_segundo_amostragem = -1

        # Estado detalhado de cada agente para exibição em tempo real
        self.telemetria_agentes = {
            "visao": {
                "papel": "Detectar BBox, classificar porte (m) e autuar risco (>60km/h)",
                "ativos": 0,
                "contagem_tipos": {"Carro": 0, "Moto": 0, "Onibus": 0, "Caminhao": 0},
                "infracoes_ativas": 0,
                "status": "Varrendo ROIs a 30 FPS",
            },
            "fiscal_tancredo": {
                "nome": "Agente Fiscal 1 (Av. Tancredo Neves)",
                "papel": "Medir fila fisica nas 6 faixas (SE/NW) e calcular pressao arterial",
                "fila_se_m": 0.0,
                "fila_nw_m": 0.0,
                "fila_total_m": 0.0,
                "capacidade_m": 280.0,
                "ocupacao_pct": 0.0,
                "parados": 0,
                "espera_max_s": 0.0,
                "pressao": 0.0,
                "mensagem": "Monitorando corredor principal...",
            },
            "fiscal_joao_ouro": {
                "nome": "Agente Fiscal 2 (R. Joao Ouro + Alca)",
                "papel": "Medir fila semaforizada, monitorar alca livre e pedir alivio",
                "fila_semaforo_m": 0.0,
                "capacidade_m": 100.0,
                "ocupacao_pct": 0.0,
                "parados_semaforo": 0,
                "veiculos_alca": 0,
                "espera_max_s": 0.0,
                "pressao": 0.0,
                "mensagem": "Monitorando acesso transversal...",
            },
            "coordenador": {
                "nome": "Agente Coordenador Preditivo (Central)",
                "papel": "Arbitrar pressao (P1 vs P2), prever gargalos e chavear fases",
                "regra_ativa": "Iniciando Onda Verde na Av. Tancredo Neves",
                "comparativo": "P1(Tancredo)=0.0 vs P2(Joao Ouro)=0.0",
                "proxima_condicao": "Verde minimo de seguranca em andamento",
                "intervencoes": 0,
            },
        }

        from src.dominio.matriz_peas import integrar_peas_na_telemetria

        integrar_peas_na_telemetria(self.telemetria_agentes)

        self.log_mensagens = deque(maxlen=4)
        self._ultimo_segundo_log = -1
        self._registrar_evento(
            "SISTEMA",
            "COORDENADOR",
            "Malha Tancredo Neves x Joao Ouro iniciada (Zero colisoes ativo).",
        )

    def _registrar_evento(self, origem, destino, conteudo):
        t_str = f"{int(self.mundo.t):03d}s"
        self.log_mensagens.appendleft((t_str, origem, destino, conteudo))
        self.historico_mensagens.append({
            "tempo_s": round(self.mundo.t, 1),
            "origem": origem,
            "destino": destino,
            "conteudo": conteudo,
        })

    def estado_sinal_para_grupo(self, grupo):
        if grupo is None:
            return "VERDE"
        if grupo == self.grupo_verde:
            return "AMARELO" if self.em_amarelo else "VERDE"
        return "VERMELHO"

    def _iniciar_troca_fase(self, novo_grupo, motivo_coordenador):
        if self.em_amarelo or self.grupo_verde == novo_grupo:
            return
        self.em_amarelo = True
        self.proximo_grupo_verde = novo_grupo
        self.tempo_fase = 0.0
        self.telemetria_agentes["coordenador"]["regra_ativa"] = (
            f"AMARELO DE SEGURANCA -> {motivo_coordenador}"
        )
        self.telemetria_agentes["coordenador"]["intervencoes"] += 1
        self._registrar_evento("COORDENADOR", "SEMAFORO", f"Acionou AMARELO ({motivo_coordenador})")

    def atualizar_agentes_e_semaforo(self, dt):
        """Executa o ciclo Percepção -> Mensagem Fiscal -> Deliberação do Coordenador -> Ação Semafórica."""
        self.tempo_fase += dt

        # 1. AGENTE DE VISÃO COMPUTACIONAL: classifica veículos e detecta infrações
        contagem = {"Carro": 0, "Moto": 0, "Onibus": 0, "Caminhao": 0}
        infracoes_ativas = 0
        for v in self.mundo.veiculos:
            contagem[v.tipo] = contagem.get(v.tipo, 0) + 1
            em_risco = v.velocidade_kmh > 60.0 or v.frenagem_brusca
            if em_risco:
                infracoes_ativas += 1
                if v.id not in self.infracoes_vistas:
                    self.infracoes_vistas.add(v.id)
                    self.total_infracoes += 1
                    motivo_inf = (
                        f"Excesso vel. {int(v.velocidade_kmh)}km/h"
                        if v.velocidade_kmh > 60.0
                        else "Frenagem brusca"
                    )
                    self.historico_infracoes.append({
                        "tempo_s": round(self.mundo.t, 1),
                        "id_veiculo": v.id,
                        "tipo_veiculo": v.tipo,
                        "comprimento_m": v.comprimento_m,
                        "velocidade_kmh": round(v.velocidade_kmh, 1),
                        "motivo_infracao": "Excesso de Velocidade (>60 km/h)" if v.velocidade_kmh > 60.0 else "Frenagem Brusca",
                    })
                    self._registrar_evento(
                        "VISAO_CV",
                        "FISCAL",
                        f"Autuado {v.id} ({v.tipo} {v.comprimento_m}m): {motivo_inf}",
                    )
            self.ultimo_veiculo_detectado = (
                f"{v.id} {v.tipo} ({v.comprimento_m}m) a {int(v.velocidade_kmh)}km/h"
            )

        visao = self.telemetria_agentes["visao"]
        visao["ativos"] = len(self.mundo.veiculos)
        visao["contagem_tipos"] = contagem
        visao["infracoes_ativas"] = infracoes_ativas

        # 2. AGENTE FISCAL 1 (Av. Pres. Tancredo Neves - SE e NW)
        veics_se = self.mundo.veiculos_na_roi(ROI_TANCREDO_SE, ("SE",))
        veics_nw = self.mundo.veiculos_na_roi(ROI_TANCREDO_NW, ("NW",))
        parados_se = [v for v in veics_se if v.parado]
        parados_nw = [v for v in veics_nw if v.parado]

        fila_se_m = round(sum(v.comprimento_m + v.gap_m for v in parados_se), 1)
        fila_nw_m = round(sum(v.comprimento_m + v.gap_m for v in parados_nw), 1)
        fila_tc_m = round(fila_se_m + fila_nw_m, 1)
        parados_tc = len(parados_se) + len(parados_nw)
        espera_max_tc = max((v.tempo_parado for v in parados_se + parados_nw), default=0.0)

        f1 = self.telemetria_agentes["fiscal_tancredo"]
        f1["fila_se_m"] = fila_se_m
        f1["fila_nw_m"] = fila_nw_m
        f1["fila_total_m"] = fila_tc_m
        f1["ocupacao_pct"] = min(100.0, round((fila_tc_m / f1["capacidade_m"]) * 100.0, 1))
        f1["parados"] = parados_tc
        f1["espera_max_s"] = round(espera_max_tc, 1)
        # Pressão P1 combina ocupação física + peso de veículos pesados/fluxo + espera
        f1["pressao"] = round(
            f1["ocupacao_pct"] * 0.7 + espera_max_tc * 1.8 + len(veics_se + veics_nw) * 1.2, 1
        )
        if f1["ocupacao_pct"] > 45:
            f1["mensagem"] = f"ALERTA: Fila arterial alta ({fila_tc_m}m). Solicita Onda Verde!"
        elif parados_tc > 0:
            f1["mensagem"] = f"Retencao moderada ({parados_tc} veic / {fila_tc_m}m)."
        else:
            f1["mensagem"] = f"Escoamento livre ({len(veics_se + veics_nw)} veic na ROI)."

        # 3. AGENTE FISCAL 2 (R. João Ouro: Travessia + Conversão à Direita Semaforizada)
        veics_jo_sem = self.mundo.veiculos_na_roi(ROI_JOAO_OURO, ("JO_X", "JO_R"))
        veics_jo_alca = [v for v in self.mundo.veiculos if v.rota.familia == "JO_R"]
        parados_jo = [v for v in veics_jo_sem if v.parado]
        fila_jo_m = round(sum(v.comprimento_m + v.gap_m for v in parados_jo), 1)
        espera_max_jo = max((v.tempo_parado for v in parados_jo), default=0.0)

        f2 = self.telemetria_agentes["fiscal_joao_ouro"]
        f2["fila_semaforo_m"] = fila_jo_m
        f2["ocupacao_pct"] = min(100.0, round((fila_jo_m / f2["capacidade_m"]) * 100.0, 1))
        f2["parados_semaforo"] = len(parados_jo)
        f2["veiculos_alca"] = len(veics_jo_alca)
        f2["espera_max_s"] = round(espera_max_jo, 1)
        # Pressão P2 cresce forte quando há carros esperando para atravessar o canteiro
        f2["pressao"] = round(
            f2["ocupacao_pct"] * 0.85 + espera_max_jo * 2.6 + len(parados_jo) * 4.5, 1
        )
        if fila_jo_m >= 18.0 or espera_max_jo >= 10.0:
            f2["mensagem"] = (
                f"SOLICITA ALIVIO: Fila={fila_jo_m}m (Espera {espera_max_jo:.0f}s)"
            )
        elif len(parados_jo) > 0:
            f2["mensagem"] = f"Aguardando abertura ({len(parados_jo)} veic, {fila_jo_m}m)"
        else:
            f2["mensagem"] = f"Sem fila no semaforo | Alca livre: {len(veics_jo_alca)} veic"

        # 4. AGENTE COORDENADOR PREDITIVO: delibera sobre os pacotes dos Fiscais 1 e 2
        coord = self.telemetria_agentes["coordenador"]
        p1, p2 = f1["pressao"], f2["pressao"]
        coord["comparativo"] = f"P1(Tancredo)={p1:.1f} vs P2(Joao Ouro)={p2:.1f}"

        # Emite pacote periódico no barramento a cada 4 segundos simulados
        seg_atual = int(self.mundo.t)
        if seg_atual != self._ultimo_segundo_log and seg_atual % 4 == 0:
            self._ultimo_segundo_log = seg_atual
            self._registrar_evento(
                "FISCAIS_1_2",
                "COORDENADOR",
                f"Tancredo={fila_tc_m}m (P1={p1:.0f}) | JoaoOuro={fila_jo_m}m (P2={p2:.0f})",
            )

        # Tratamento da transição de AMARELO
        if self.em_amarelo:
            restante = max(0.0, self.duracao_amarelo - self.tempo_fase)
            coord["proxima_condicao"] = (
                f"Limpando cruzamento ({restante:.1f}s p/ abrir {self.proximo_grupo_verde})"
            )
            if self.tempo_fase >= self.duracao_amarelo:
                self.em_amarelo = False
                self.grupo_verde = self.proximo_grupo_verde
                self.tempo_fase = 0.0
                alvo_nome = (
                    "Av. Tancredo Neves (Onda Verde)"
                    if self.grupo_verde == "PRINCIPAL"
                    else "R. Joao Ouro (Travessia do Canteiro)"
                )
                coord["regra_ativa"] = f"Sinal VERDE aberto para {alvo_nome}"
                self._registrar_evento(
                    "COORDENADOR", "SEMAFORO", f"Abriu VERDE -> {alvo_nome}"
                )
            return

        # Modo Semáforo Fixo (Baseline Cego)
        if self.modo_controle == "FIXO":
            rest = max(0.0, self.ciclo_fixo_s - self.tempo_fase)
            coord["regra_ativa"] = "BASELINE FIXO: Ignora sensores e alterna a cada 18s"
            coord["proxima_condicao"] = f"Troca automatica cega em {rest:.1f}s"
            if self.tempo_fase >= self.ciclo_fixo_s:
                novo = "TRANSVERSAL" if self.grupo_verde == "PRINCIPAL" else "PRINCIPAL"
                self._iniciar_troca_fase(novo, "Fim do temporizador fixo (18s)")
            return

        # Modo SMA Inteligente (Deliberação baseada em Pressão e Fila Física em Metros)
        if self.grupo_verde == "PRINCIPAL":
            if self.tempo_fase < self.verde_min_tancredo:
                rest = self.verde_min_tancredo - self.tempo_fase
                coord["regra_ativa"] = "SMA: Garantindo verde minimo na Av. Tancredo Neves"
                coord["proxima_condicao"] = f"Avaliara pedidos do Fiscal 2 em {rest:.1f}s"
            elif (
                (fila_jo_m >= 18.0 and p2 > p1 * 0.75)
                or espera_max_jo >= 12.0
            ):
                self._iniciar_troca_fase(
                    "TRANSVERSAL",
                    f"Alivio Joao Ouro (Fila={fila_jo_m}m, Espera={espera_max_jo:.0f}s)",
                )
            elif self.tempo_fase >= self.verde_max_tancredo and fila_jo_m > 0.0:
                self._iniciar_troca_fase(
                    "TRANSVERSAL",
                    f"Tempo max na Tancredo atingido com {parados_jo} veic na Joao Ouro",
                )
            else:
                coord["regra_ativa"] = (
                    "SMA: Mantendo ONDA VERDE na Tancredo (P1 domina ou Joao Ouro livre)"
                )
                coord["proxima_condicao"] = (
                    "Abre Joao Ouro se Fila >= 18m ou Espera >= 12s"
                )
        else:
            # Verde atual na R. João Ouro
            if self.tempo_fase < self.verde_min_joao_ouro:
                rest = self.verde_min_joao_ouro - self.tempo_fase
                coord["regra_ativa"] = "SMA: Escoando travessia da R. Joao Ouro pelo canteiro"
                coord["proxima_condicao"] = f"Verde minimo transversal ({rest:.1f}s)"
            elif fila_jo_m < 5.0 and not self.mundo.zona_ocupada(ZONA_CRUZAMENTO):
                self._iniciar_troca_fase(
                    "PRINCIPAL",
                    "Fila da R. Joao Ouro zerada -> Retornando Onda Verde p/ Tancredo",
                )
            elif self.tempo_fase >= self.verde_max_joao_ouro:
                self._iniciar_troca_fase(
                    "PRINCIPAL",
                    f"Limite transversal ({self.verde_max_joao_ouro:.0f}s) -> Priorizando Tancredo",
                )
            else:
                rest = self.verde_max_joao_ouro - self.tempo_fase
                coord["regra_ativa"] = (
                    f"SMA: Descarregando fila da R. Joao Ouro ({fila_jo_m}m restantes)"
                )
                coord["proxima_condicao"] = (
                    f"Volta p/ Tancredo ao esvaziar ROI ou em {rest:.1f}s"
                )

    # ------------------------------------------------------------------ Desenho do Mapa
    def desenhar_cenario(self, canvas):
        w, h = self.largura_mapa, self.altura_mapa
        # Gramado urbano
        canvas[:h, :w] = (38, 74, 40)

        # Pista Norte da Av. Pres. Tancredo Neves (3 faixas sentido Noroeste <-)
        cv2.rectangle(canvas, (0, PISTA_NW_Y[0]), (w, PISTA_NW_Y[1]), (48, 49, 52), -1)
        # Pista Sul da Av. Pres. Tancredo Neves (3 faixas sentido Sudeste ->)
        cv2.rectangle(canvas, (0, PISTA_SE_Y[0]), (w, PISTA_SE_Y[1]), (48, 49, 52), -1)

        # Canteiro Central Físico (com abertura central para travessia da João Ouro)
        ab_x1, ab_x2 = ABERTURA_CANTEIRO_X
        cv2.rectangle(canvas, (0, CANTEIRO_Y[0]), (ab_x1, CANTEIRO_Y[1]), (32, 92, 42), -1)
        cv2.rectangle(canvas, (0, CANTEIRO_Y[0]), (ab_x1, CANTEIRO_Y[1]), (185, 185, 185), 2)
        cv2.rectangle(canvas, (ab_x2, CANTEIRO_Y[0]), (w, CANTEIRO_Y[1]), (32, 92, 42), -1)
        cv2.rectangle(canvas, (ab_x2, CANTEIRO_Y[0]), (w, CANTEIRO_Y[1]), (185, 185, 185), 2)

        # Asfalto na abertura do canteiro e na R. João Ouro
        cv2.rectangle(canvas, (ab_x1, CANTEIRO_Y[0]), (ab_x2, CANTEIRO_Y[1]), (52, 53, 57), -1)
        cv2.rectangle(canvas, (JOAO_OURO_X[0], PISTA_SE_Y[1]), (JOAO_OURO_X[1], h), (48, 49, 52), -1)

        # Corredor pavimentado da alça livre à direita (curva suave da R. João Ouro p/ Tancredo SE)
        poligono_alca_asfalto = np.array(
            [
                [482, 540],
                [530, 540],
                [558, 492],
                [605, 458],
                [650, PISTA_SE_Y[1]],
                [530, PISTA_SE_Y[1]],
                [500, 480],
            ],
            np.int32,
        )
        cv2.fillPoly(canvas, [poligono_alca_asfalto], (48, 49, 52))

        # Ilha Triangular de Canalização (separa a travessia semaforizada da alça livre)
        pts_ilha = np.array([[485, PISTA_SE_Y[1]], [555, PISTA_SE_Y[1]], [492, 512]], np.int32)
        cv2.fillPoly(canvas, [pts_ilha], (32, 92, 42))
        cv2.polylines(canvas, [pts_ilha], True, (215, 215, 215), 2, cv2.LINE_AA)

        # Linhas divisórias das 3 faixas da Tancredo (NW e SE)
        for y_div in (235, 270, 380, 415):
            for x in range(0, w, 28):
                if ab_x1 - 10 <= x <= ab_x2 + 10 and 340 <= y_div <= 450:
                    continue
                cv2.line(canvas, (x, y_div), (x + 15, y_div), (210, 210, 210), 1)

        # Divisória amarela dupla na R. João Ouro (entre faixa de cruzamento e faixa da alça)
        for y in range(int(LINHA_RETENCAO_JO_Y) + 8, h, 22):
            cv2.line(canvas, (480, y), (480, y + 12), (0, 200, 240), 2)

        # Setas direcionais pintadas no pavimento
        for x_seta in (160, 740):
            # Sentido SE (->)
            cv2.arrowedLine(canvas, (x_seta, 397), (x_seta + 28, 397), (150, 150, 155), 2, tipLength=0.35)
            # Sentido NW (<-)
            cv2.arrowedLine(canvas, (x_seta + 28, 252), (x_seta, 252), (150, 150, 155), 2, tipLength=0.35)

        # Linhas de retenção semafóricas (vermelho/branco)
        cv2.line(
            canvas,
            (int(LINHA_RETENCAO_SE_X), PISTA_SE_Y[0]),
            (int(LINHA_RETENCAO_SE_X), PISTA_SE_Y[1]),
            (235, 235, 235),
            3,
        )
        cv2.line(
            canvas,
            (int(LINHA_RETENCAO_NW_X), PISTA_NW_Y[0]),
            (int(LINHA_RETENCAO_NW_X), PISTA_NW_Y[1]),
            (235, 235, 235),
            3,
        )
        # Linhas de retenção semafóricas (R. João Ouro com retenção nas duas faixas)
        cv2.line(
            canvas,
            (JOAO_OURO_X[0], int(LINHA_RETENCAO_JO_Y)),
            (528, int(LINHA_RETENCAO_JO_Y)),
            (235, 235, 235),
            3,
        )

        # Desenho das ROIs da Visão Computacional
        overlay = canvas.copy()
        for rx1, ry1, rx2, ry2 in (ROI_TANCREDO_SE, ROI_TANCREDO_NW, ROI_JOAO_OURO):
            cv2.rectangle(overlay, (rx1, ry1), (rx2, ry2), (0, 200, 255), -1)
        cv2.addWeighted(overlay, 0.10, canvas, 0.90, 0, canvas)

        for rx1, ry1, rx2, ry2 in (ROI_TANCREDO_SE, ROI_TANCREDO_NW, ROI_JOAO_OURO):
            cv2.rectangle(canvas, (rx1, ry1), (rx2, ry2), (0, 215, 255), 1, cv2.LINE_AA)

        # Rótulos das vias no cenário
        cv2.putText(
            canvas,
            "AV. PRES. TANCREDO NEVES (3 FAIXAS SENTIDO NOROESTE <-)",
            (42, PISTA_NW_Y[0] - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (220, 235, 220),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            "AV. PRES. TANCREDO NEVES (3 FAIXAS SENTIDO SUDESTE ->)",
            (42, PISTA_SE_Y[1] + 16),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (220, 235, 220),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            "CANTEIRO CENTRAL",
            (140, CANTEIRO_Y[0] + 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (210, 245, 210),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            "R. JOAO OURO",
            (315, h - 18),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.46,
            (235, 235, 235),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            "ALCA LIVRE (DE A PREFERENCIA)",
            (555, 515),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.36,
            (180, 240, 255),
            1,
            cv2.LINE_AA,
        )

    def _desenhar_caixa_semaforo(self, canvas, x, y, estado, titulo):
        cv2.rectangle(canvas, (x, y), (x + 26, y + 62), (20, 22, 25), -1)
        cv2.rectangle(canvas, (x, y), (x + 26, y + 62), (170, 170, 170), 1)
        cor_r = (0, 0, 255) if estado == "VERMELHO" else (45, 45, 70)
        cor_y = (0, 215, 255) if estado == "AMARELO" else (45, 65, 70)
        cor_g = (0, 245, 0) if estado == "VERDE" else (45, 70, 45)
        cv2.circle(canvas, (x + 13, y + 13), 6, cor_r, -1, cv2.LINE_AA)
        cv2.circle(canvas, (x + 13, y + 31), 6, cor_y, -1, cv2.LINE_AA)
        cv2.circle(canvas, (x + 13, y + 49), 6, cor_g, -1, cv2.LINE_AA)
        cv2.putText(
            canvas,
            titulo,
            (x - 8, y - 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.32,
            (240, 240, 240),
            1,
            cv2.LINE_AA,
        )

    def desenhar_semaforos_e_agentes_no_mapa(self, canvas):
        est_princ = self.estado_sinal_para_grupo("PRINCIPAL")
        est_trans = self.estado_sinal_para_grupo("TRANSVERSAL")

        # 1. Semáforos da Av. Tancredo Neves (Sincronizados no Grupo PRINCIPAL)
        # Pista Sul (Sentido Sudeste ->): ponta oeste do canteiro central
        self._desenhar_caixa_semaforo(canvas, 392, 294, est_princ, "SEM-TANCREDO")
        # Pista Norte (Sentido Noroeste <-): ponta leste do canteiro central
        self._desenhar_caixa_semaforo(canvas, 542, 294, est_princ, "SEM-TANCREDO")

        # 2. Semáforos da R. João Ouro (Sincronizados no Grupo TRANSVERSAL)
        # Semáforo Esquerdo (faixa que cruza e converte para a Tancredo NW)
        self._desenhar_caixa_semaforo(canvas, 396, 466, est_trans, "SEM-JOAO OURO")
        # Semáforo Lateral Direito (controla os veículos que vão entrar à direita na Tancredo SE)
        self._desenhar_caixa_semaforo(canvas, 528, 466, est_trans, "SEM-JOAO OURO")

        # Badges dos Agentes Fiscais e Coordenador diretamente no mapa (junto aos carros)
        f1 = self.telemetria_agentes["fiscal_tancredo"]
        f2 = self.telemetria_agentes["fiscal_joao_ouro"]
        coord = self.telemetria_agentes["coordenador"]

        # Caixa Agente Fiscal 1 (Monitorando Tancredo Neves)
        cv2.rectangle(canvas, (22, 20), (355, 112), (24, 30, 40), -1)
        cv2.rectangle(canvas, (22, 20), (355, 112), (0, 210, 255), 1)
        cv2.putText(
            canvas,
            "AGENTE FISCAL 1: AV. TANCREDO NEVES",
            (32, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (0, 225, 255),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            f"Funcao: Somar fila fisica (SE+NW) | Capacidade: {int(f1['capacidade_m'])}m",
            (32, 60),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.34,
            (200, 210, 220),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            f"Fila: {f1['fila_total_m']}m ({f1['ocupacao_pct']}%) | Parados: {f1['parados']} | P1={f1['pressao']}",
            (32, 80),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.36,
            (120, 245, 140),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            f"Acao: {f1['mensagem'][:46]}",
            (32, 100),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.34,
            (255, 235, 150),
            1,
            cv2.LINE_AA,
        )
        # Linha conectando Agente Fiscal 1 à ROI da Tancredo
        cv2.line(canvas, (180, 112), (180, ROI_TANCREDO_SE[1]), (0, 210, 255), 1, cv2.LINE_AA)

        # Caixa Agente Coordenador Preditivo (Central)
        cv2.rectangle(canvas, (380, 20), (938, 112), (28, 26, 44), -1)
        cv2.rectangle(canvas, (380, 20), (938, 112), (120, 245, 120), 1)
        cv2.putText(
            canvas,
            f"AGENTE COORDENADOR PREDITIVO ({self.modo_controle}) - DELIBERACAO EM TEMPO REAL",
            (392, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (120, 250, 120),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            f"Balanco de Pressao: {coord['comparativo']} | Fase: {self.grupo_verde} ({self.tempo_fase:.1f}s)",
            (392, 62),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.36,
            (240, 240, 240),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            f"Decisao: {coord['regra_ativa'][:68]}",
            (392, 83),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.36,
            (100, 225, 255),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            f"Gatilho: {coord['proxima_condicao'][:68]}",
            (392, 102),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.34,
            (200, 200, 215),
            1,
            cv2.LINE_AA,
        )
        # Linha do Coordenador até o semáforo do canteiro central
        cv2.line(canvas, (405, 112), (405, 294), (120, 245, 120), 1, cv2.LINE_AA)

        # Caixa Agente Fiscal 2 (Monitorando R. João Ouro + Alça Livre)
        cv2.rectangle(canvas, (22, 535), (375, 626), (24, 30, 40), -1)
        cv2.rectangle(canvas, (22, 535), (375, 626), (255, 195, 70), 1)
        cv2.putText(
            canvas,
            "AGENTE FISCAL 2: R. JOAO OURO + ALCA LIVRE",
            (32, 554),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.40,
            (80, 210, 255),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            f"Fila Semaforo: {f2['fila_semaforo_m']}m ({f2['ocupacao_pct']}%) | Alca Livre: {f2['veiculos_alca']} veic",
            (32, 575),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.35,
            (140, 245, 150),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            f"Espera Max: {f2['espera_max_s']}s | Pressao P2={f2['pressao']}",
            (32, 595),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.35,
            (240, 240, 240),
            1,
            cv2.LINE_AA,
        )
        cv2.putText(
            canvas,
            f"Acao: {f2['mensagem'][:48]}",
            (32, 614),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.34,
            (255, 225, 130),
            1,
            cv2.LINE_AA,
        )
        cv2.line(canvas, (375, 580), (ROI_JOAO_OURO[0], 580), (255, 195, 70), 1, cv2.LINE_AA)

    def desenhar_veiculos_com_visao_computacional(self, canvas):
        cores_corpo = {
            "Carro": (225, 155, 55),     # Azul claro
            "Moto": (80, 215, 95),       # Verde
            "Caminhao": (55, 125, 225),  # Laranja
            "Onibus": (45, 195, 245),    # Amarelo ouro
        }

        for v in self.mundo.veiculos:
            pts = np.array([[int( round(px) ), int( round(py) )] for px, py in v.poligono()], np.int32)
            cor = cores_corpo.get(v.tipo, (200, 160, 60))

            # Corpo orientado 2D do veículo
            cv2.fillPoly(canvas, [pts], cor, cv2.LINE_AA)

            # Para-brisa frontal para indicar claramente a frente do veículo
            c, s = math.cos(v.theta), math.sin(v.theta)
            fx = int(round(v.x + (v.L * 0.28) * c))
            fy = int(round(v.y + (v.L * 0.28) * s))
            cv2.circle(canvas, (fx, fy), max(2, int(v.W * 0.25)), (245, 245, 255), -1, cv2.LINE_AA)

            # Bounding Box da Visão Computacional (Vermelho = Risco/Infração, Verde = Regular)
            em_risco = v.velocidade_kmh > 60.0 or v.frenagem_brusca
            cor_bbox = (45, 45, 255) if em_risco else (55, 235, 65)
            cv2.polylines(canvas, [pts], True, cor_bbox, 2 if em_risco else 1, cv2.LINE_AA)

            # Etiqueta compacta da IA sobre o veículo
            vel_int = int(round(v.velocidade_kmh))
            etiqueta = f"{v.id} {v.tipo[0]}:{v.comprimento_m:.0f}m {vel_int}k"
            if em_risco:
                etiqueta += " [RISCO]"
            elif v.aguardando:
                curto = {
                    "VERMELHO": "SINAL",
                    "AMARELO": "AMAR",
                    "CONFLITO": "CONF",
                    "SEM_ESPACO": "FILA",
                    "PREFERENCIA": "PREF",
                }.get(v.aguardando, v.aguardando)
                etiqueta += f" [{curto}]"

            bx1, by1, _, _ = v.bbox()
            tx = max(4, min(self.largura_mapa - 115, int(bx1)))
            ty = max(125, int(by1) - 4)
            cv2.putText(
                canvas,
                etiqueta,
                (tx, ty),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.31,
                cor_bbox,
                1,
                cv2.LINE_AA,
            )

    def desenhar_barramento_mensagens(self, canvas):
        """Desenha na faixa inferior o log de comunicação FIPA/SMA entre os agentes em tempo real."""
        y0 = self.altura_mapa
        w = self.largura_mapa
        cv2.rectangle(canvas, (0, y0), (w, self.altura), (18, 21, 27), -1)
        cv2.line(canvas, (0, y0), (w, y0), (70, 85, 105), 2)

        cv2.putText(
            canvas,
            "BARRAMENTO DE COMUNICACAO MULTIAGENTE AO VIVO (PERCEPCAO -> MENSAGEM -> DELIBERACAO -> ACAO):",
            (16, y0 + 22),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (0, 220, 255),
            1,
            cv2.LINE_AA,
        )

        for idx, (t_str, orig, dest, msg) in enumerate(self.log_mensagens):
            yl = y0 + 46 + idx * 21
            cor_orig = (120, 240, 140) if "COORD" in orig else ((80, 190, 255) if "FISCAL" in orig else (255, 190, 90))
            cab = f"[{t_str}] {orig} -> {dest}:"
            cv2.putText(
                canvas,
                cab,
                (18, yl),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.36,
                cor_orig,
                1,
                cv2.LINE_AA,
            )
            cv2.putText(
                canvas,
                msg[:88],
                (255, yl),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.36,
                (230, 235, 240),
                1,
                cv2.LINE_AA,
            )

    def desenhar_painel_lateral_agentes(self, canvas):
        """Desenha o painel direito detalhando a função e telemetria de cada um dos 4 agentes."""
        px = self.largura_mapa
        cv2.rectangle(canvas, (px, 0), (self.largura, self.altura), (22, 25, 32), -1)
        cv2.line(canvas, (px, 0), (px, self.altura), (75, 85, 105), 2)

        # Cabeçalho
        cv2.rectangle(canvas, (px, 0), (self.largura, 64), (30, 36, 46), -1)
        cv2.putText(
            canvas,
            "PAINEL DE AGENTES (SMA)",
            (px + 16, 26),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.58,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )
        sobreposicoes = self.mundo.contar_sobreposicoes()
        cor_col = (90, 245, 110) if sobreposicoes == 0 else (60, 60, 255)
        cv2.putText(
            canvas,
            f"Colisoes/Sobreposicoes: {sobreposicoes} (Fisica Verificada) | {self._resumo_demanda()}",
            (px + 16, 49),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.35,
            cor_col,
            1,
            cv2.LINE_AA,
        )

        y = 76
        # Card 1: Agente de Visão Computacional
        vis = self.telemetria_agentes["visao"]
        ct = vis["contagem_tipos"]
        y = self._desenhar_card_agente(
            canvas,
            px + 12,
            y,
            self.largura - 12,
            142,
            "1. AGENTE VISAO COMPUTACIONAL (OpenCV)",
            (0, 215, 255),
            [
                f"Papel: {vis['papel'][:58]}",
                vis["peas_painel"],
                f"Ativos: {vis['ativos']} (Car:{ct['Carro']} Moto:{ct['Moto']} Onib:{ct['Onibus']} Cam:{ct['Caminhao']})",
                f"Infracoes Autuadas: {self.total_infracoes} total ({vis['infracoes_ativas']} na cena)",
                f"Ultima Leitura: {self.ultimo_veiculo_detectado[:44]}",
            ],
        )

        # Card 2: Agente Fiscal 1 (Av. Pres. Tancredo Neves)
        f1 = self.telemetria_agentes["fiscal_tancredo"]
        y = self._desenhar_card_agente(
            canvas,
            px + 12,
            y + 10,
            self.largura - 12,
            168,
            "2. AGENTE FISCAL 1 (AV. TANCREDO NEVES)",
            (80, 235, 130),
            [
                f"Papel: {f1['papel'][:58]}",
                f1["peas_painel"],
                f"Fila SE: {f1['fila_se_m']}m | Fila NW: {f1['fila_nw_m']}m | Total: {f1['fila_total_m']}m",
                f"Ocupacao ROI: {f1['ocupacao_pct']}% | Parados: {f1['parados']} | Espera Max: {f1['espera_max_s']}s",
                f"Pressao Arterial Calculada (P1): {f1['pressao']}",
                f"Pacote -> Coord: {f1['mensagem'][:45]}",
            ],
            barra_pct=f1["ocupacao_pct"],
        )

        # Card 3: Agente Fiscal 2 (R. João Ouro + Alça Livre)
        f2 = self.telemetria_agentes["fiscal_joao_ouro"]
        y = self._desenhar_card_agente(
            canvas,
            px + 12,
            y + 10,
            self.largura - 12,
            168,
            "3. AGENTE FISCAL 2 (R. JOAO OURO + ALCA)",
            (80, 195, 255),
            [
                f"Papel: {f2['papel'][:58]}",
                f2["peas_painel"],
                f"Fila Semaforo: {f2['fila_semaforo_m']}m / {int(f2['capacidade_m'])}m ({f2['parados_semaforo']} parados)",
                f"Alca Livre Triangular: {f2['veiculos_alca']} veic | Espera Max: {f2['espera_max_s']}s",
                f"Pressao Transversal Calculada (P2): {f2['pressao']}",
                f"Pacote -> Coord: {f2['mensagem'][:45]}",
            ],
            barra_pct=f2["ocupacao_pct"],
        )

        # Card 4: Agente Coordenador Preditivo
        coord = self.telemetria_agentes["coordenador"]
        cor_modo = (80, 245, 120) if self.modo_controle == "SMA" else (70, 90, 255)
        y = self._desenhar_card_agente(
            canvas,
            px + 12,
            y + 10,
            self.largura - 12,
            165,
            f"4. AGENTE COORDENADOR ({self.modo_controle})",
            cor_modo,
            [
                f"Papel: {coord['papel'][:58]}",
                coord["peas_painel"],
                f"Disputa: {coord['comparativo']}",
                f"Decisao: {coord['regra_ativa'][:46]}",
                f"Proximo Passo: {coord['proxima_condicao'][:44]}",
                f"Intervencoes Semaf.: {coord['intervencoes']} | Concluidos: {self.mundo.veiculos_concluidos}",
            ],
        )

        # Controles de teclado no rodapé
        y_rod = self.altura - 78
        cv2.rectangle(canvas, (px + 12, y_rod), (self.largura - 12, self.altura - 10), (28, 33, 42), -1)
        cv2.rectangle(canvas, (px + 12, y_rod), (self.largura - 12, self.altura - 10), (65, 75, 95), 1)
        cv2.putText(
            canvas,
            "[M] SMA/Fixo | [ESPACO] Pausa | [R] Reinicia | [I] Digita demanda",
            (px + 20, y_rod + 22),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.34,
            (0, 225, 255),
            1,
            cv2.LINE_AA,
        )
        cor_campo = (0, 220, 255) if self.editando_demanda else (215, 220, 230)
        cv2.putText(
            canvas,
            self._texto_campo_demanda()[:64],
            (px + 20, y_rod + 48),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.36,
            cor_campo,
            1,
            cv2.LINE_AA,
        )

    def _desenhar_card_agente(
        self, canvas, x1, y1, x2, altura, titulo, cor_titulo, linhas, barra_pct=None
    ):
        y2 = y1 + altura
        cv2.rectangle(canvas, (x1, y1), (x2, y2), (30, 35, 45), -1)
        cv2.rectangle(canvas, (x1, y1), (x2, y2), cor_titulo, 1)
        cv2.putText(
            canvas,
            titulo,
            (x1 + 10, y1 + 20),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.40,
            cor_titulo,
            1,
            cv2.LINE_AA,
        )
        yt = y1 + 40
        for linha in linhas:
            cv2.putText(
                canvas,
                linha,
                (x1 + 10, yt),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.33,
                (230, 235, 240),
                1,
                cv2.LINE_AA,
            )
            yt += 19

        if barra_pct is not None:
            bx1, by1, bx2, by2 = x1 + 10, y2 - 14, x2 - 10, y2 - 6
            cv2.rectangle(canvas, (bx1, by1), (bx2, by2), (50, 55, 68), -1)
            cor_b = (
                (65, 225, 95)
                if barra_pct < 45
                else ((50, 195, 245) if barra_pct < 75 else (55, 55, 245))
            )
            larg_b = int((bx2 - bx1) * min(1.0, barra_pct / 100.0))
            if larg_b > 0:
                cv2.rectangle(canvas, (bx1, by1), (bx1 + larg_b, by2), cor_b, -1)
        return y2

    def _resumo_demanda(self):
        if self.mundo.quantidade_alvo is not None:
            return f"Veiculos alvo: {self.mundo.quantidade_alvo}"
        return f"Fluxo: {self.mundo.taxa_fluxo:.1f}x"

    def _texto_campo_demanda(self):
        if self.erro_demanda and self.editando_demanda:
            return self.erro_demanda
        if self.editando_demanda:
            return f"Demanda: {self.buffer_demanda}_  Enter confirma | Esc cancela"
        return f"Demanda [I]: {self._resumo_demanda()} | ex.: 40v ou 1.5x"

    def aplicar_texto_demanda(self, texto: str) -> str:
        """Aplica a quantidade exata de veículos ou a taxa digitada pelo usuário."""
        from src.dominio.entrada_demanda import aplicar_no_mundo, descrever_pedido

        pedido = aplicar_no_mundo(self.mundo, texto)
        self.editando_demanda = False
        self.buffer_demanda = ""
        self.erro_demanda = ""
        return descrever_pedido(pedido)

    def processar_tecla_demanda(self, key: int) -> bool:
        """
        Consome a tecla quando o campo de demanda está aberto.
        Retorna True se a tecla não deve acionar outro atalho.
        """
        if key in (255, -1):
            return False
        if not self.editando_demanda:
            if key in (ord("i"), ord("I")):
                self.editando_demanda = True
                self.buffer_demanda = ""
                self.erro_demanda = ""
                return True
            return False
        if key in (13, 10):
            self._confirmar_campo_demanda()
            return True
        if key == 27:
            self.editando_demanda = False
            self.buffer_demanda = ""
            self.erro_demanda = ""
            return True
        if key in (8, 127):
            self.erro_demanda = ""
            self.buffer_demanda = self.buffer_demanda[:-1]
            return True
        if 32 <= key <= 126:
            caractere = chr(key)
            if caractere.lower() in "0123456789vtx.=," and len(self.buffer_demanda) < 16:
                self.erro_demanda = ""
                self.buffer_demanda += caractere
            return True
        return True

    def _confirmar_campo_demanda(self):
        from src.dominio.entrada_demanda import EntradaDemandaInvalida

        try:
            self.aplicar_texto_demanda(self.buffer_demanda)
        except EntradaDemandaInvalida as erro:
            self.editando_demanda = True
            self.erro_demanda = str(erro)

    def _amostrar_telemetria(self):
        seg_int = int(self.mundo.t)
        if seg_int != self._ultimo_segundo_amostragem:
            self._ultimo_segundo_amostragem = seg_int
            f1 = self.telemetria_agentes["fiscal_tancredo"]
            f2 = self.telemetria_agentes["fiscal_joao_ouro"]
            self.historico_telemetria.append({
                "tempo_s": seg_int,
                "modo_controle": self.modo_controle,
                "grupo_verde": self.grupo_verde,
                "em_amarelo": int(self.em_amarelo),
                "fila_tancredo_m": f1["fila_total_m"],
                "fila_joao_ouro_m": f2["fila_semaforo_m"],
                "ocupacao_tancredo_pct": f1["ocupacao_pct"],
                "ocupacao_joao_ouro_pct": f2["ocupacao_pct"],
                "veiculos_parados": f1["parados"] + f2["parados_semaforo"],
                "pressao_p1_arterial": f1["pressao"],
                "pressao_p2_transversal": f2["pressao"],
                "veiculos_ativos": len(self.mundo.veiculos),
                "total_infracoes": self.total_infracoes,
            })
            from src.aplicacao.relatorio_agentes import isolar_amostra

            self.historico_agentes.extend(
                isolar_amostra(self.telemetria_agentes, seg_int, self.modo_controle)
            )

    def passo_simulacao(self, dt=1.0 / 30.0):
        """Executa um passo completo do mundo físico e dos agentes (útil para testes e loop GUI)."""
        self.mundo.passo(dt, self.estado_sinal_para_grupo)
        self.atualizar_agentes_e_semaforo(dt)
        self._amostrar_telemetria()

    def salvar_dados_sessao(self):
        """Salva a telemetria, mensagens FIPA e infrações da sessão ao vivo em CSVs em dados/."""
        if not self.historico_telemetria and not self.historico_mensagens:
            return None

        import pandas as pd
        df_telem = (
            pd.DataFrame(self.historico_telemetria)
            if self.historico_telemetria
            else pd.DataFrame(
                columns=[
                    "tempo_s", "modo_controle", "grupo_verde", "em_amarelo",
                    "fila_tancredo_m", "fila_joao_ouro_m", "ocupacao_tancredo_pct",
                    "ocupacao_joao_ouro_pct", "veiculos_parados", "pressao_p1_arterial",
                    "pressao_p2_transversal", "veiculos_ativos", "total_infracoes",
                ]
            )
        )
        df_msgs = (
            pd.DataFrame(self.historico_mensagens)
            if self.historico_mensagens
            else pd.DataFrame(columns=["tempo_s", "origem", "destino", "conteudo"])
        )
        df_infr = (
            pd.DataFrame(self.historico_infracoes)
            if self.historico_infracoes
            else pd.DataFrame(
                columns=[
                    "tempo_s", "id_veiculo", "tipo_veiculo", "comprimento_m",
                    "velocidade_kmh", "motivo_infracao",
                ]
            )
        )

        c1 = self.repositorio.salvar_telemetria_ao_vivo(df_telem)
        c2 = self.repositorio.salvar_mensagens_agentes_ao_vivo(df_msgs)
        c3 = self.repositorio.salvar_infracoes_ao_vivo(df_infr)
        relatorios = self.salvar_relatorios_agentes()

        print("\n=====================================================================")
        print(" SESSAO AO VIVO FINALIZADA E DADOS GRAVADOS COM SUCESSO EM dados/:")
        print(f"  1. Telemetria segundo a segundo: {os.path.basename(c1)} ({len(df_telem)} registros)")
        print(f"  2. Barramento FIPA dos Agentes:  {os.path.basename(c2)} ({len(df_msgs)} mensagens)")
        print(f"  3. Infracoes Autuadas na Camera: {os.path.basename(c3)} ({len(df_infr)} infracoes)")
        for agente, caminho in relatorios.items():
            if agente == "dashboard":
                continue
            print(f"  - Relatorio isolado ({agente}): {os.path.basename(caminho)}")
        print(f"  - Dashboard individual: {os.path.basename(relatorios['dashboard'])}")
        print("=====================================================================\n")
        return c1, c2, c3

    def salvar_relatorios_agentes(self):
        """Persiste um CSV por agente e o dashboard 2x2 de funcionamento."""
        import pandas as pd

        from src.aplicacao.relatorio_agentes import ORDEM_AGENTES, colunas_do_agente, serie_por_agente
        from src.apresentacao.visualizador_dashboards import VisualizadorDashboards

        grupos = serie_por_agente(self.historico_agentes)
        caminhos = {}
        for agente in ORDEM_AGENTES:
            df_agente = pd.DataFrame(grupos[agente], columns=list(colunas_do_agente(agente)))
            caminhos[agente] = self.repositorio.salvar_relatorio_agente(agente, df_agente)
        caminhos["dashboard"] = VisualizadorDashboards(self.repositorio).exibir_dashboard_agentes(
            self.historico_agentes
        )
        return caminhos

    def gerar_relatorio_funcionamento(self, segundos=4.0, dt=0.5):
        """Roda a simulação sem abrir janela e grava o relatório individual dos 4 agentes."""
        passos = max(1, int(round(float(segundos) / float(dt))))
        for _ in range(passos):
            self.passo_simulacao(dt)
        return self.salvar_relatorios_agentes()

    def renderizar_quadro(self):
        canvas = np.zeros((self.altura, self.largura, 3), dtype=np.uint8)
        self.desenhar_cenario(canvas)
        self.desenhar_veiculos_com_visao_computacional(canvas)
        self.desenhar_semaforos_e_agentes_no_mapa(canvas)
        self.desenhar_barramento_mensagens(canvas)
        self.desenhar_painel_lateral_agentes(canvas)
        return canvas

    def executar(self):
        nome_janela = (
            "Centro de Controle SMA Aracaju - Av. Tancredo Neves x R. Joao Ouro"
        )
        cv2.namedWindow(nome_janela, cv2.WINDOW_AUTOSIZE)

        print("\n=====================================================================")
        print(" SIMULADOR AO VIVO: AV. PRES. TANCREDO NEVES x R. JOÃO OURO (SMA)")
        print(" - Geometria anti-colisão verificada (0 sobreposições)")
        print(" - Painel detalhado da função e comunicação de cada Agente de IA")
        print(" - Teclas: [M] SMA vs Fixo | [ESPACO] Pausa | [I] Demanda | [Q] Sair")
        print("=====================================================================\n")

        fps_alvo = 30
        dt = 1.0 / fps_alvo

        while True:
            t_inicio = time.time()

            if not self.pausado:
                self.passo_simulacao(dt)

            canvas = self.renderizar_quadro()

            if self.pausado:
                cv2.rectangle(canvas, (310, 285), (650, 355), (18, 20, 26), -1)
                cv2.rectangle(canvas, (310, 285), (650, 355), (0, 220, 255), 2)
                cv2.putText(
                    canvas,
                    "SIMULACAO PAUSADA (ESPACO)",
                    (332, 327),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.62,
                    (0, 220, 255),
                    2,
                    cv2.LINE_AA,
                )

            cv2.imshow(nome_janela, canvas)

            key = cv2.waitKey(20) & 0xFF
            if self.processar_tecla_demanda(key):
                pass
            elif key in (ord("q"), ord("Q"), 27):
                break
            elif key == ord(" "):
                self.pausado = not self.pausado
            elif key in (ord("m"), ord("M")):
                self.modo_controle = "FIXO" if self.modo_controle == "SMA" else "SMA"
                self._registrar_evento(
                    "OPERADOR",
                    "COORDENADOR",
                    f"Modo alterado para {self.modo_controle}",
                )
            elif key in (ord("r"), ord("R")):
                self.__init__(semente=random.randint(1, 9999))
            elif key in (ord("+"), ord("=")):
                self.mundo.quantidade_alvo = None
                self.mundo.taxa_fluxo = min(2.5, self.mundo.taxa_fluxo + 0.25)
            elif key in (ord("-"), ord("_")):
                self.mundo.quantidade_alvo = None
                self.mundo.taxa_fluxo = max(0.25, self.mundo.taxa_fluxo - 0.25)

            t_gasto = time.time() - t_inicio
            if dt - t_gasto > 0:
                time.sleep(dt - t_gasto)

        cv2.destroyAllWindows()
        self.salvar_dados_sessao()
        print("Simulador encerrado.")


def main():
    sim = SimuladorAoVivo()
    sim.executar()


if __name__ == "__main__":
    main()
