"""
Camada de Dados / Infraestrutura: Integração com o simulador microscópico Eclipse SUMO via TraCI.
"""

import os
from pathlib import Path
import subprocess
import sys
from typing import Optional
import pandas as pd

try:
    import traci
    import sumolib
    SUMO_DISPONIVEL = True
except ImportError:
    SUMO_DISPONIVEL = False


class SumoTrafficAdapter:
    """
    Adaptador TraCI para o Eclipse SUMO: conecta os agentes inteligentes
    ao semáforo microscópico e às vias de Aracaju.
    """

    def __init__(self, pasta_sumo: Optional[str] = None):
        if pasta_sumo is None:
            raiz_projeto = Path(__file__).resolve().parents[2]
            self.pasta_sumo = os.path.join(raiz_projeto, "sumo_aracaju")
        else:
            self.pasta_sumo = pasta_sumo

        self.nod_file = os.path.join(self.pasta_sumo, "aracaju.nod.xml")
        self.edg_file = os.path.join(self.pasta_sumo, "aracaju.edg.xml")
        self.net_file = os.path.join(self.pasta_sumo, "aracaju.net.xml")
        self.rou_file = os.path.join(self.pasta_sumo, "aracaju.rou.xml")
        self.cfg_file = os.path.join(self.pasta_sumo, "aracaju.sumocfg")

    def _localizar_binario(self, nome_binario: str) -> str:
        """Localiza o executável do SUMO (sumo, sumo-gui ou netconvert) no venv ou PATH."""
        scripts_dir = os.path.dirname(sys.executable)
        candidato_venv = os.path.join(scripts_dir, f"{nome_binario}.exe")
        if os.path.exists(candidato_venv):
            return candidato_venv

        if SUMO_DISPONIVEL:
            try:
                return sumolib.checkBinary(nome_binario)
            except Exception:
                pass
        return nome_binario

    def garantir_rede_compilada(self) -> bool:
        """Usa o netconvert do SUMO para compilar os nós e arestas de Aracaju em aracaju.net.xml."""
        if os.path.exists(self.net_file):
            return True

        netconvert_bin = self._localizar_binario("netconvert")
        cmd = [
            netconvert_bin,
            "--node-files", self.nod_file,
            "--edge-files", self.edg_file,
            "--output-file", self.net_file,
            "--no-turnarounds", "true",
        ]
        resultado = subprocess.run(cmd, capture_output=True, text=True, check=False)
        return resultado.returncode == 0 and os.path.exists(self.net_file)

    def _medir_fila_fisica_via(self, edge_id: str):
        """Mede a fila física somando os comprimentos dos veículos retidos/lentos (< 1.5 m/s)."""
        if not edge_id:
            return 0.0, 0
        try:
            veiculos = traci.edge.getLastStepVehicleIDs(edge_id)
        except Exception:
            return 0.0, 0

        fila_metros = 0.0
        qtd_parados = 0
        for vid in veiculos:
            vel = traci.vehicle.getSpeed(vid)
            if vel < 1.5:
                comp = traci.vehicle.getLength(vid)
                fila_metros += comp + 1.5
                qtd_parados += 1
        return round(fila_metros, 1), qtd_parados

    def executar_simulacao_sumo(self, modo="sma", usar_gui=False, passos=300, delay_ms=70) -> pd.DataFrame:
        """
        Roda o SUMO via TraCI:
        - modo='baseline': Semáforo de ciclo fixo (25s principal / 25s transversal)
        - modo='sma': SMA adaptativo com controle dinâmico por fila métrica
        """
        if not SUMO_DISPONIVEL:
            raise RuntimeError("Biblioteca traci/eclipse-sumo não instalada.")

        if not self.garantir_rede_compilada():
            raise RuntimeError("Não foi possível compilar a rede aracaju.net.xml com netconvert.")

        binario = self._localizar_binario("sumo-gui" if usar_gui else "sumo")
        cmd = [
            binario,
            "-c", self.cfg_file,
            "--no-step-log", "true",
            "--waiting-time-memory", "1000",
            "--time-to-teleport", "-1",
        ]
        if usar_gui:
            cmd.extend([
                "--start",
                "-d", str(delay_ms),
                "--window-size", "1280,720",
            ])
            gui_settings = os.path.join(self.pasta_sumo, "gui-settings.xml")
            if os.path.exists(gui_settings):
                cmd.extend(["-g", gui_settings])

        historico = []

        traci.start(cmd)
        try:
            tls_list = traci.trafficlight.getIDList()
            tls_id = tls_list[0] if tls_list else "cruzamento_tancredo_joao_ouro"

            edges_existentes = set(traci.edge.getIDList())
            if "av_tancredo_se_in" in edges_existentes:
                edge_princ_1 = "av_tancredo_se_in"
                edge_princ_2 = "av_tancredo_nw_in"
                edge_trans_1 = "r_joao_ouro_in" if "r_joao_ouro_in" in edges_existentes else "r_joao_ouro_tronco"
                edge_trans_2 = "r_joao_ouro_alca" if "r_joao_ouro_alca" in edges_existentes else ("r_joao_ouro_alca_1" if "r_joao_ouro_alca_1" in edges_existentes else "")
            else:
                edge_princ_1 = "av_beira_mar_entrada"
                edge_princ_2 = "av_beira_mar_oposta_in"
                edge_trans_1 = "av_tancredo_entrada"
                edge_trans_2 = "av_tancredo_oposta_in"

            logicas = traci.trafficlight.getAllProgramLogics(tls_id)
            fases = logicas[0].phases if logicas else []
            fase_verde_principal = 0
            fase_verde_transversal = 2 if len(fases) > 2 else (1 if len(fases) > 1 else 0)
            links = traci.trafficlight.getControlledLinks(tls_id)

            for idx_fase, fase in enumerate(fases):
                estado = fase.state
                for idx_link, grupo_link in enumerate(links):
                    if grupo_link and idx_link < len(estado) and estado[idx_link] in ("G", "g"):
                        origem = grupo_link[0][0]
                        destino = grupo_link[0][1]
                        if ("tancredo_se" in origem and "tancredo_se" in destino) or ("beira_mar" in origem and "beira_mar" in destino):
                            fase_verde_principal = idx_fase
                            break
                        elif "joao_ouro" in origem or "tancredo_entrada" in origem:
                            fase_verde_transversal = idx_fase
                            break

            tempo_na_fase_atual = 0
            fase_atual = fase_verde_principal
            traci.trafficlight.setPhase(tls_id, fase_atual)

            for passo in range(1, passos + 1):
                traci.simulationStep()
                tempo_na_fase_atual += 1

                fila_p1, par_p1 = self._medir_fila_fisica_via(edge_princ_1)
                fila_p2, par_p2 = (
                    self._medir_fila_fisica_via(edge_princ_2) if edge_princ_2 else (0.0, 0)
                )
                fila_t1, par_t1 = self._medir_fila_fisica_via(edge_trans_1)
                fila_t2, par_t2 = (
                    self._medir_fila_fisica_via(edge_trans_2) if edge_trans_2 else (0.0, 0)
                )

                fila_principal_m = fila_p1 + fila_p2
                fila_transversal_m = fila_t1 + fila_t2
                parados_total = par_p1 + par_p2 + par_t1 + par_t2

                espera_p = traci.edge.getWaitingTime(edge_princ_1)
                if edge_princ_2 and edge_princ_2 in edges_existentes:
                    espera_p += traci.edge.getWaitingTime(edge_princ_2)

                espera_t = traci.edge.getWaitingTime(edge_trans_1)
                if edge_trans_2 and edge_trans_2 in edges_existentes:
                    espera_t += traci.edge.getWaitingTime(edge_trans_2)

                espera_total = espera_p + espera_t

                acao_agente = "Ciclo Fixo"

                if modo == "baseline":
                    if tempo_na_fase_atual >= 25:
                        fase_atual = (
                            fase_verde_transversal
                            if fase_atual == fase_verde_principal
                            else fase_verde_principal
                        )
                        traci.trafficlight.setPhase(tls_id, fase_atual)
                        tempo_na_fase_atual = 0
                else:
                    if fase_atual == fase_verde_principal:
                        if tempo_na_fase_atual >= 15 and (
                            (fila_transversal_m > 30.0 and fila_principal_m < 35.0)
                            or tempo_na_fase_atual >= 50
                        ):
                            fase_atual = fase_verde_transversal
                            traci.trafficlight.setPhase(tls_id, fase_atual)
                            tempo_na_fase_atual = 0
                            acao_agente = "Abriu R. Joao Ouro (Alivio)"
                        else:
                            traci.trafficlight.setPhase(tls_id, fase_verde_principal)
                            acao_agente = "Priorizou Av. Tancredo Neves"
                    else:
                        if tempo_na_fase_atual >= 8 and (
                            fila_transversal_m < 10.0 or tempo_na_fase_atual >= 15
                        ):
                            fase_atual = fase_verde_principal
                            traci.trafficlight.setPhase(tls_id, fase_atual)
                            tempo_na_fase_atual = 0
                            acao_agente = "Retornou Verde p/ Av. Tancredo"
                        else:
                            traci.trafficlight.setPhase(tls_id, fase_verde_transversal)
                            acao_agente = "Escoando R. Joao Ouro"

                historico.append(
                    {
                        "passo_s": passo,
                        "modo": modo.upper(),
                        "fila_beira_mar_metros": round(fila_principal_m, 1),
                        "fila_tancredo_metros": round(fila_transversal_m, 1),
                        "fila_tancredo_principal_m": round(fila_principal_m, 1),
                        "fila_joao_ouro_m": round(fila_transversal_m, 1),
                        "fila_total_metros": round(fila_principal_m + fila_transversal_m, 1),
                        "veiculos_parados": int(parados_total),
                        "tempo_espera_acumulado_s": round(espera_total, 1),
                        "acao_semaforo": acao_agente,
                    }
                )
        finally:
            traci.close()

        return pd.DataFrame(historico)

