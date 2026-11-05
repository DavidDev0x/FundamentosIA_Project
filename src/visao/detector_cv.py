import os
import numpy as np
import pandas as pd

try:
    import cv2
    OPENCV_DISPONIVEL = True
except ImportError:
    OPENCV_DISPONIVEL = False

TAMANHOS_VEICULOS = {
    "Moto": 2.0,
    "Carro": 4.5,
    "Caminhao": 9.0,
    "Onibus": 12.0,
}


class DetectorVisaoComputacional:
    """
    Camada de Visão Computacional (OpenCV):
    Responsável por processar os frames das câmeras nos cruzamentos de Aracaju,
    definir a ROI (Região de Interesse da fila), classificar o porte físico
    dos veículos (em metros) e alimentar o Agente Fiscal Local.
    """

    def __init__(self, capacidade_roi_metros=150.0):
        self.capacidade_roi_metros = capacidade_roi_metros

    def classificar_porte_por_comprimento(self, comprimento_m):
        """Classifica o veículo com base na medição da caixa delimitadora (bounding box)."""
        if comprimento_m <= 2.8:
            return "Moto", TAMANHOS_VEICULOS["Moto"]
        elif comprimento_m <= 6.5:
            return "Carro", TAMANHOS_VEICULOS["Carro"]
        elif comprimento_m <= 10.5:
            return "Caminhao", TAMANHOS_VEICULOS["Caminhao"]
        return "Onibus", TAMANHOS_VEICULOS["Onibus"]

    def processar_deteccoes_camera(self, df_limpo):
        """
        Recebe as leituras de rastreamento da câmera, aplica a medição física de ROI
        e consolida os pacotes por minuto para os Agentes Fiscais.
        """
        df = df_limpo.copy()
        if "tamanho_metros" not in df.columns:
            df["tamanho_metros"] = df["tipo_veiculo"].map(TAMANHOS_VEICULOS).fillna(4.5)

        df["minuto"] = pd.to_datetime(df["timestamp"]).dt.floor("min")

        por_veiculo = (
            df.groupby(["cruzamento", "minuto", "id_veiculo"], as_index=False)
            .agg(
                tipo_veiculo=("tipo_veiculo", "first"),
                velocidade_media_veiculo=("velocidade_kmh", "mean"),
                tamanho_metros_veiculo=("tamanho_metros", "max"),
                excesso_velocidade=("excesso_velocidade", "max"),
                aceleracao_brusca=("aceleracao_brusca", "max"),
                comportamento_risco=("comportamento_risco", "max"),
            )
        )

        agregado = (
            por_veiculo.groupby(["cruzamento", "minuto"], as_index=False)
            .agg(
                volume_veiculos=("id_veiculo", "nunique"),
                velocidade_media=("velocidade_media_veiculo", "mean"),
                tamanho_total_metros=("tamanho_metros_veiculo", "sum"),
                veiculos_excesso_velocidade=("excesso_velocidade", "sum"),
                veiculos_aceleracao_brusca=("aceleracao_brusca", "sum"),
                veiculos_risco=("comportamento_risco", "sum"),
            )
        )
        agregado["velocidade_media"] = agregado["velocidade_media"].round(2)
        agregado["tamanho_total_metros"] = agregado["tamanho_total_metros"].round(1)
        return agregado

    def renderizar_frame_deteccao_opencv(self, df_limpo, caminho_saida):
        """
        Usa OpenCV para renderizar e anotar o frame da câmera de monitoramento de Aracaju
        com Região de Interesse (ROI), Bounding Boxes dos veículos, tamanho em metros
        e alerta visual de infração/risco.
        """
        if not OPENCV_DISPONIVEL:
            return None

        largura, altura = 960, 560
        frame = np.full((altura, largura, 3), (38, 42, 46), dtype=np.uint8)

        # 1. Desenha a via (Av. Beira Mar x Av. Tancredo Neves)
        cv2.rectangle(frame, (0, 150), (largura, 430), (62, 65, 70), -1)
        cv2.rectangle(frame, (680, 0), (920, altura), (62, 65, 70), -1)

        # Faixas de rolamento e linha de retenção do semáforo
        for x in range(20, 650, 45):
            cv2.line(frame, (x, 290), (x + 25, 290), (210, 210, 210), 2)
        cv2.line(frame, (655, 155), (655, 425), (255, 255, 255), 5)

        # Faixa de pedestres
        for y in range(165, 420, 24):
            cv2.rectangle(frame, (665, y), (695, y + 12), (230, 230, 230), -1)

        # 2. Desenha a ROI (Região de Interesse do Agente Fiscal)
        roi_pts = np.array([[40, 160], [650, 160], [650, 420], [40, 420]], np.int32)
        overlay = frame.copy()
        cv2.fillPoly(overlay, [roi_pts], (90, 70, 20))
        cv2.addWeighted(overlay, 0.18, frame, 0.82, 0, frame)
        cv2.polylines(frame, [roi_pts], True, (0, 215, 255), 2)
        cv2.putText(
            frame,
            "ROI - ZONA DE DETECCAO DE FILA (AGENTE FISCAL)",
            (50, 142),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 215, 255),
            2,
        )

        # 3. Seleciona veículos variados (Onibus, Caminhao, Carro, Moto) do dataset para exibir no frame
        cruzamento_alvo = "Av_Beira_Mar_x_Tancredo"
        df_cruz = df_limpo[df_limpo["cruzamento"] == cruzamento_alvo].drop_duplicates(
            subset=["id_veiculo"]
        )
        partes = []
        for t_veic, qtd in [("Onibus", 1), ("Caminhao", 1), ("Carro", 3), ("Moto", 1)]:
            sub = df_cruz[df_cruz["tipo_veiculo"] == t_veic].head(qtd)
            if not sub.empty:
                partes.append(sub)
        amostra = pd.concat(partes, ignore_index=True).head(6) if partes else df_cruz.head(6)

        escala_px_por_metro = 10.5
        posicoes_fila = [
            (620, 215, -8),
            (415, 215, 16),
            (215, 215, -8),
            (620, 355, -8),
            (415, 355, 16),
            (215, 355, -8),
        ]

        metros_detectados = 0.0
        alertas_risco = 0

        for idx, (_, veic) in enumerate(amostra.iterrows()):
            if idx >= len(posicoes_fila):
                break
            tipo = veic["tipo_veiculo"]
            tam_m = float(veic.get("tamanho_metros", TAMANHOS_VEICULOS.get(tipo, 4.5)))
            vel = float(veic["velocidade_kmh"])
            risco = int(veic.get("comportamento_risco", 0))

            metros_detectados += tam_m + 1.5
            alertas_risco += risco

            comp_px = int(max(26, tam_m * escala_px_por_metro))
            larg_px = 22 if tipo == "Moto" else (48 if tipo in ("Onibus", "Caminhao") else 38)

            x_dir, y_centro, offset_label = posicoes_fila[idx]
            x1 = max(48, x_dir - comp_px)
            y1 = y_centro - larg_px // 2
            x2 = x_dir
            y2 = y_centro + larg_px // 2

            # Corpo do veículo diferenciado por porte
            cores_veiculo = {
                "Onibus": (50, 165, 230),
                "Caminhao": (70, 120, 200),
                "Carro": (180, 130, 70),
                "Moto": (160, 200, 80),
            }
            cor_veic = cores_veiculo.get(tipo, (180, 130, 70))
            cv2.rectangle(frame, (x1 + 3, y1 + 3), (x2 - 3, y2 - 3), cor_veic, -1)

            # Bounding Box da Visão Computacional (Vermelho = Risco/Infração, Verde = Normal)
            cor_bbox = (60, 60, 255) if risco else (60, 235, 60)
            cv2.rectangle(frame, (x1, y1), (x2, y2), cor_bbox, 2)

            label = f"{veic['id_veiculo']} {tipo} ({tam_m}m) {int(vel)}km/h"
            if risco:
                label += " [RISCO]"
            y_texto = (y1 + offset_label) if offset_label < 0 else (y2 + offset_label)
            cv2.putText(
                frame,
                label,
                (x1, y_texto),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.42,
                cor_bbox,
                1,
                cv2.LINE_AA,
            )

        # Semáforo visual no cruzamento
        cv2.rectangle(frame, (662, 65), (702, 145), (25, 25, 25), -1)
        cv2.circle(frame, (682, 82), 9, (60, 60, 120), -1)
        cv2.circle(frame, (682, 105), 9, (60, 120, 120), -1)
        cv2.circle(frame, (682, 128), 10, (50, 245, 50), -1)
        cv2.putText(
            frame,
            "SINAL: VERDE ADAPTATIVO (SMA)",
            (712, 110),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            (80, 245, 80),
            1,
        )

        # 4. Painel HUD Superior (Telemetria do Agente Fiscal)
        cv2.rectangle(frame, (15, 12), (645, 115), (22, 24, 28), -1)
        cv2.rectangle(frame, (15, 12), (645, 115), (100, 100, 100), 1)
        ocupacao_pct = min(100.0, (metros_detectados / self.capacidade_roi_metros) * 100.0)

        cv2.putText(
            frame,
            "CAM-01 ARACAJU: Av. Pres. Tancredo Neves x R. Joao Ouro (OpenCV + ROI)",
            (28, 36),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (255, 255, 255),
            1,
        )
        cv2.putText(
            frame,
            f"Veiculos Detectados: {len(amostra)} | Fila Fisica Medida: {metros_detectados:.1f}m ({ocupacao_pct:.1f}%)",
            (28, 66),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            (120, 240, 120),
            1,
        )
        cv2.putText(
            frame,
            f"Alertas de Excesso Velocidade / Aceleracao Brusca: {alertas_risco} veiculos",
            (28, 96),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            (90, 140, 255),
            1,
        )

        cv2.imwrite(caminho_saida, frame)
        return caminho_saida
