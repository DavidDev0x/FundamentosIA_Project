"""
Ponto de Entrada Principal (CLI) - Plataforma SMA de Trânsito Inteligente de Aracaju.
Malha Real: Av. Pres. Tancredo Neves x R. João Ouro.
"""

import argparse
import os
import sys

# Garante o carregamento do pacote src na raiz do projeto
RAIZ_PROJETO = os.path.dirname(os.path.abspath(__file__))
if RAIZ_PROJETO not in sys.path:
    sys.path.insert(0, RAIZ_PROJETO)

from src.aplicacao.simulador_service import SimuladorService
from src.apresentacao.visualizador_dashboards import VisualizadorDashboards
from src.apresentacao.simulador_ao_vivo import SimuladorAoVivo
from src.dominio.matriz_peas import renderizar_matriz_peas_texto


def main():
    parser = argparse.ArgumentParser(
        description="Plataforma SMA de Trânsito de Aracaju (Visão Computacional + SUMO + Arquitetura em Camadas)"
    )
    parser.add_argument(
        "--ao-vivo",
        action="store_true",
        help="Abre o Centro de Controle Interativo em Tempo Real (OpenCV) com tráfego animado, bounding boxes e IA ao vivo",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Abre a janela gráfica interativa do SUMO (sumo-gui) para acompanhar os veículos e semáforos ao vivo",
    )
    parser.add_argument(
        "--delay",
        type=int,
        default=80,
        help="Velocidade da animação no SUMO GUI em milissegundos por passo (padrão: 80ms)",
    )
    parser.add_argument(
        "--passos",
        type=int,
        default=240,
        help="Quantidade de passos de simulação no SUMO (padrão: 240 passos)",
    )
    parser.add_argument(
        "--abrir-frame",
        action="store_true",
        help="Abre automaticamente a imagem da câmera OpenCV (visao_computacional_aracaju.png)",
    )
    parser.add_argument(
        "--peas",
        action="store_true",
        help="Exibe a matriz PEAS formal dos 4 agentes e encerra",
    )
    parser.add_argument(
        "--relatorio-agentes",
        action="store_true",
        help="Gera o CSV e o dashboard de funcionamento de cada um dos 4 agentes, sem abrir janela",
    )
    parser.add_argument(
        "--segundos",
        type=float,
        default=8.0,
        help="Duração da sessão usada por --relatorio-agentes (padrão: 8 segundos simulados)",
    )
    parser.add_argument(
        "--demanda",
        default="",
        help="Quantidade exata de veiculos (40 ou 40v) ou taxa de demanda (1.5x). No modo ao vivo, tambem da para digitar com a tecla I",
    )
    args = parser.parse_args()

    if args.peas:
        print(renderizar_matriz_peas_texto())
        return

    if args.relatorio_agentes:
        print("=== RELATÓRIO INDIVIDUAL DOS 4 AGENTES ===")
        sim = SimuladorAoVivo(semente=42)
        if args.demanda:
            print(sim.aplicar_texto_demanda(args.demanda))
        caminhos = sim.gerar_relatorio_funcionamento(segundos=args.segundos, dt=0.5)
        for agente, caminho in caminhos.items():
            print(f"  {agente}: {caminho}")
        return

    if args.demanda and not args.ao_vivo:
        from src.dominio.entrada_demanda import descrever_pedido, interpretar_entrada_demanda

        pedido = interpretar_entrada_demanda(args.demanda)
        print(descrever_pedido(pedido))
        print(pedido)
        return

    # Modo 1: Centro de Controle Interativo Ao Vivo (OpenCV)
    if args.ao_vivo:
        sim = SimuladorAoVivo()
        if args.demanda:
            print(sim.aplicar_texto_demanda(args.demanda))
        sim.executar()
        return

    # Modo 2: Pipeline Completo de Simulação e Validação em Camadas
    print("=====================================================================")
    print(" PLATAFORMA SMA DE TRÂNSITO - ARQUITETURA LIMPA (ARACAJU)            ")
    print(" Malha: Av. Pres. Tancredo Neves x R. João Ouro                      ")
    print("=====================================================================\n")

    app_service = SimuladorService()

    # 1. Pipeline de Visão Computacional (OpenCV + Detecção Tancredo x João Ouro)
    app_service.executar_pipeline_visao_computacional()

    # 2. Simulação Microscópica Real no SUMO via TraCI (Baseline vs SMA)
    app_service.executar_comparativo_sumo(
        usar_gui=args.gui, passos=args.passos, delay_ms=args.delay
    )

    # 3. Renderização dos Dashboards Comparativos do SUMO
    ui = VisualizadorDashboards()
    ui.exibir_dashboard()

    if args.abrir_frame:
        caminho_frame = os.path.join(app_service.repositorio.diretorio_base, "visao_computacional_aracaju.png")
        if os.path.exists(caminho_frame):
            try:
                os.startfile(caminho_frame)
            except Exception:
                pass

    print("\n=====================================================================")
    print(" EXECUÇÃO CONCLUÍDA COM SUCESSO! DADOS REAIS GERADOS EM dados/:")
    print("  1. visao_computacional_aracaju.png  (Frame Real OpenCV + 4 Agentes)")
    print("  2. historico_sumo_traci.csv         (Telemetria Segundo a Segundo SUMO)")
    print("  3. comparativo_baseline_vs_sma.csv  (Métricas Fixo vs SMA)")
    print("  4. dashboard_sumo_comparativo.png   (Gráfico Comparativo SUMO)")
    print("=====================================================================")


if __name__ == "__main__":
    main()

