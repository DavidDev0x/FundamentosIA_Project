"""
Camada de Domínio: modelo físico microscópico do trecho real
Av. Pres. Tancredo Neves x R. João Ouro (Aracaju/SE).

- Coordenadas em pixels do mapa (1 m = PX_POR_METRO px), sem dependência de OpenCV.
- Orientação (mapa girado para a Tancredo ficar na horizontal):
    * Pista norte  -> sentido NW (veículos andam para a esquerda, -x), 3 faixas
    * Canteiro central com abertura semaforizada
    * Pista sul    -> sentido SE (veículos andam para a direita, +x), 3 faixas
    * R. João Ouro chega por baixo: faixa da esquerda cruza a pista SE pela abertura e
      converte para a pista NW (semaforizada); faixa da direita usa a alça livre da ilha
      triangular e entra na pista SE ("Dê a preferência").

Regras de trânsito garantidas pelo modelo:
    * Parada com a FRENTE do veículo antes da linha de retenção (vermelho / amarelo com parada segura)
    * Distância de segurança (car-following com velocidade segura e trava rígida anti-colisão)
    * Não entrar na área de conflito se ela estiver ocupada por fluxo conflitante
    * Não entrar no cruzamento sem espaço para sair (não bloquear o cruzamento)
    * "Dê a preferência" na alça livre
"""

import math
import random

from .entidades import TAMANHOS_VEICULOS

PX_POR_METRO = 8.0

LARGURA_MAPA = 960
ALTURA_MAPA = 640

# --- Geometria (pixels) ---------------------------------------------------------
PISTA_NW_Y = (200, 305)
CANTEIRO_Y = (305, 345)
PISTA_SE_Y = (345, 450)
ABERTURA_CANTEIRO_X = (420, 540)
JOAO_OURO_X = (430, 530)

NW_FAIXAS_Y = (217.5, 252.5, 287.5)
SE_FAIXAS_Y = (362.5, 397.5, 432.5)
JO_CRUZAMENTO_X = 455.0
JO_ALCA_X = 505.0

LINHA_RETENCAO_SE_X = 410.0
LINHA_RETENCAO_NW_X = 550.0
LINHA_RETENCAO_JO_Y = 462.0
LINHA_PREFERENCIA_ALCA_Y = 528.0

# Áreas de conflito (x1, y1, x2, y2)
ZONA_CRUZAMENTO = (426.0, 345.0, 484.0, 450.0)   # travessia da João Ouro sobre a pista SE
ZONA_CONVERSAO = (380.0, 268.0, 486.0, 345.0)    # abertura do canteiro + entrada na faixa 3 da pista NW
ZONA_INTERCALACAO_ALCA = (530.0, 415.0, 690.0, 450.0)

# --- Parâmetros físicos -----------------------------------------------------------
PERFIS = {
    "Moto": {"largura_m": 0.9, "acel": 3.0, "gap_m": 1.0, "vmax_kmh": 55.0},
    "Carro": {"largura_m": 1.9, "acel": 2.5, "gap_m": 1.5, "vmax_kmh": 50.0},
    "Caminhao": {"largura_m": 2.5, "acel": 1.3, "gap_m": 2.0, "vmax_kmh": 42.0},
    "Onibus": {"largura_m": 2.6, "acel": 1.2, "gap_m": 2.5, "vmax_kmh": 42.0},
}
DECEL_CONFORTO = 3.0          # m/s²
DECEL_MAXIMA = 7.5            # m/s² (emergência)
LIMIAR_FRENAGEM_BRUSCA = 4.5  # m/s²
VEL_PARADO_MS = 1.4           # ~5 km/h
PROB_INFRATOR = 0.12

DEMANDA_VEIC_POR_S = {"SE": 0.50, "NW": 0.42, "JO_X": 0.10, "JO_R": 0.08}
PESOS_TIPO_TANCREDO = (("Carro", 0.62), ("Moto", 0.20), ("Onibus", 0.10), ("Caminhao", 0.08))
PESOS_TIPO_JOAO_OURO = (("Carro", 0.75), ("Moto", 0.20), ("Onibus", 0.02), ("Caminhao", 0.03))

MOTIVOS_ESPERA = {
    "VERMELHO": "Sinal vermelho",
    "AMARELO": "Amarelo com parada segura",
    "CONFLITO": "Area de conflito ocupada",
    "SEM_ESPACO": "Sem espaco para sair do cruzamento",
    "PREFERENCIA": "De a preferencia",
}


def poligonos_se_sobrepoem(p, q, folga=0.0):
    """Teorema do eixo separador (SAT) para polígonos convexos."""
    for poli in (p, q):
        n = len(poli)
        for i in range(n):
            x1, y1 = poli[i]
            x2, y2 = poli[(i + 1) % n]
            ax, ay = -(y2 - y1), (x2 - x1)
            norma = math.hypot(ax, ay)
            if norma == 0:
                continue
            ax, ay = ax / norma, ay / norma
            proj_p = [px * ax + py * ay for px, py in p]
            proj_q = [qx * ax + qy * ay for qx, qy in q]
            if max(proj_p) - folga <= min(proj_q) or max(proj_q) - folga <= min(proj_p):
                return False
    return True


def _retangulos_intersectam(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


class Rota:
    """Trajetória (polilinha) percorrida por um veículo, com linha de retenção e zonas de conflito."""

    def __init__(self, id_rota, familia, pontos, grupo_semaforico=None, s_parada=None,
                 s_saida=None, zonas_conflito=(), preferencia=False):
        self.id = id_rota
        self.familia = familia
        self.pontos = list(pontos)
        self.grupo_semaforico = grupo_semaforico
        self.s_parada = s_parada
        self.s_saida = s_saida
        self.zonas_conflito = tuple(zonas_conflito)
        self.preferencia = preferencia
        self.acumulado = [0.0]
        for (x1, y1), (x2, y2) in zip(self.pontos, self.pontos[1:]):
            self.acumulado.append(self.acumulado[-1] + math.hypot(x2 - x1, y2 - y1))
        self.comprimento = self.acumulado[-1]

    def posicao(self, s):
        pts = self.pontos
        if s <= 0:
            i = 0
        elif s >= self.comprimento:
            i = len(pts) - 2
        else:
            i = 0
            while i < len(pts) - 2 and self.acumulado[i + 1] < s:
                i += 1
        (x1, y1), (x2, y2) = pts[i], pts[i + 1]
        seg = self.acumulado[i + 1] - self.acumulado[i]
        f = (s - self.acumulado[i]) / seg if seg > 0 else 0.0
        return x1 + (x2 - x1) * f, y1 + (y2 - y1) * f, math.atan2(y2 - y1, x2 - x1)


def construir_rotas():
    w, h = LARGURA_MAPA, ALTURA_MAPA
    rotas = {}
    for i, y in enumerate(SE_FAIXAS_Y):
        x0 = -60.0
        rotas[f"SE_{i}"] = Rota(
            f"SE_{i}", "SE", [(x0, y), (w + 60.0, y)], "PRINCIPAL",
            s_parada=LINHA_RETENCAO_SE_X - x0,
            s_saida=ZONA_CRUZAMENTO[2] + 4 - x0,
            zonas_conflito=(ZONA_CRUZAMENTO,),
        )
    for i, y in enumerate(NW_FAIXAS_Y):
        x0 = w + 60.0
        rotas[f"NW_{i}"] = Rota(
            f"NW_{i}", "NW", [(x0, y), (-60.0, y)], "PRINCIPAL",
            s_parada=x0 - LINHA_RETENCAO_NW_X,
            s_saida=x0 - (ZONA_CONVERSAO[0] - 4),
            zonas_conflito=(ZONA_CONVERSAO,) if i == 2 else (),
        )
    y0 = h + 60.0
    jo_x = Rota(
        "JO_X", "JO_X",
        [(JO_CRUZAMENTO_X, y0), (JO_CRUZAMENTO_X, 328.0), (451.0, 308.0), (440.0, 293.0),
         (422.0, NW_FAIXAS_Y[2]), (-60.0, NW_FAIXAS_Y[2])],
        "TRANSVERSAL",
        s_parada=y0 - LINHA_RETENCAO_JO_Y,
        zonas_conflito=(ZONA_CRUZAMENTO, ZONA_CONVERSAO),
    )
    jo_x.s_saida = jo_x.acumulado[4] + (422.0 - (ZONA_CONVERSAO[0] - 4))
    rotas["JO_X"] = jo_x
    rotas["JO_R"] = Rota(
        "JO_R", "JO_R",
        [(JO_ALCA_X, y0), (JO_ALCA_X, 522.0), (516.0, 496.0), (536.0, 470.0), (562.0, 450.0),
         (592.0, 437.0), (625.0, SE_FAIXAS_Y[2]), (w + 60.0, SE_FAIXAS_Y[2])],
        "TRANSVERSAL",
        s_parada=y0 - LINHA_RETENCAO_JO_Y,
        preferencia=False,
    )
    return rotas


class Veiculo:
    def __init__(self, id_veic, tipo, rota, vmax_kmh, infrator=False, s=0.0, v=0.0):
        perfil = PERFIS[tipo]
        self.id = id_veic
        self.tipo = tipo
        self.rota = rota
        self.comprimento_m = TAMANHOS_VEICULOS[tipo]
        self.largura_m = perfil["largura_m"]
        self.gap_m = perfil["gap_m"]
        self.acel = perfil["acel"]
        self.L = self.comprimento_m * PX_POR_METRO
        self.W = self.largura_m * PX_POR_METRO
        self.gap_px = self.gap_m * PX_POR_METRO
        self.vmax = vmax_kmh / 3.6
        self.infrator = infrator
        self.s = s
        self.v = v
        self.tempo_parado = 0.0
        self.frenagem_brusca = False
        self._t_frenagem = -99.0
        self.aguardando = None
        self.x, self.y, self.theta = rota.posicao(s)

    @property
    def velocidade_kmh(self):
        return self.v * 3.6

    @property
    def parado(self):
        return self.v < VEL_PARADO_MS

    @property
    def s_frente(self):
        return self.s + self.L / 2

    def poligono(self):
        c, s = math.cos(self.theta), math.sin(self.theta)
        hl, hw = self.L / 2, self.W / 2
        return [
            (self.x + dl * c - dw * s, self.y + dl * s + dw * c)
            for dl, dw in ((hl, hw), (hl, -hw), (-hl, -hw), (-hl, hw))
        ]

    def bbox(self):
        pts = self.poligono()
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return min(xs), min(ys), max(xs), max(ys)


class MundoTrafego:
    ALCANCE_PX = 420.0

    def __init__(self, semente=None, taxa_fluxo=1.0, demanda=None):
        self.rng = random.Random(semente)
        self.rotas = construir_rotas()
        self.veiculos = []
        self.t = 0.0
        self.taxa_fluxo = taxa_fluxo
        self.quantidade_alvo = None
        self.demanda = dict(demanda if demanda is not None else DEMANDA_VEIC_POR_S)
        self._contador = 1
        self.veiculos_gerados = 0
        self.veiculos_concluidos = 0

    # ------------------------------------------------------------------ geração
    def _sortear_tipo(self, familia):
        pesos = PESOS_TIPO_JOAO_OURO if familia.startswith("JO") else PESOS_TIPO_TANCREDO
        r = self.rng.random()
        acumulado = 0.0
        for tipo, p in pesos:
            acumulado += p
            if r <= acumulado:
                return tipo
        return pesos[0][0]

    def tentar_inserir(self, rota, tipo=None, infrator=None, s=0.0):
        """Insere um veículo no início da rota somente se houver espaço físico (sem sobreposição)."""
        tipo = tipo or self._sortear_tipo(rota.familia)
        perfil = PERFIS[tipo]
        tancredo = rota.familia in ("SE", "NW")
        if infrator is None:
            infrator = tancredo and tipo in ("Carro", "Moto") and self.rng.random() < PROB_INFRATOR
        if infrator:
            vmax = self.rng.uniform(72.0, 84.0)
        else:
            vmax = perfil["vmax_kmh"] * self.rng.uniform(0.9, 1.05)
            if not tancredo:
                vmax *= 0.8
        v = Veiculo(f"V{self._contador:03d}", tipo, rota, vmax, infrator, s=s)
        livre, _ = self.distancia_livre(v)
        if livre < v.gap_px + 6:
            return None
        poli_v = v.poligono()
        bbox_v = v.bbox()
        for o in self.veiculos:
            if _retangulos_intersectam(bbox_v, o.bbox()) and poligonos_se_sobrepoem(
                poli_v, o.poligono(), folga=-2.0
            ):
                return None
        restricao = livre - v.gap_px
        if rota.s_parada is not None and v.s_frente < rota.s_parada:
            restricao = min(restricao, rota.s_parada - v.s_frente)
        v.v = min(v.vmax, math.sqrt(2 * DECEL_CONFORTO * max(0.0, restricao) / PX_POR_METRO))
        self._contador += 1
        self.veiculos_gerados += 1
        self.veiculos.append(v)
        return v

    def _gerar_veiculos(self, dt):
        for familia, taxa in self.demanda.items():
            if self.quantidade_alvo is not None and len(self.veiculos) >= self.quantidade_alvo:
                return
            if self.quantidade_alvo is not None:
                probabilidade = 1.0
            else:
                probabilidade = taxa * self.taxa_fluxo * dt
            if self.rng.random() < probabilidade:
                candidatas = [r for r in self.rotas.values() if r.familia == familia]
                self.tentar_inserir(self.rng.choice(candidatas))

    # --------------------------------------------------------------- percepção física
    def distancia_livre(self, v):
        """Distância (px) entre a frente de v e o obstáculo mais próximo à frente (ray-cast orientado)."""
        hx, hy = math.cos(v.theta), math.sin(v.theta)
        melhor, obstaculo = self.ALCANCE_PX, None
        limite2 = (self.ALCANCE_PX + 120.0) ** 2
        for o in self.veiculos:
            if o is v:
                continue
            dx, dy = o.x - v.x, o.y - v.y
            if dx * dx + dy * dy > limite2:
                continue
            lon = dx * hx + dy * hy
            if lon <= 0:
                continue
            lat = -dx * hy + dy * hx
            dth = o.theta - v.theta
            c, s = abs(math.cos(dth)), abs(math.sin(dth))
            if abs(lat) > v.W / 2 + s * o.L / 2 + c * o.W / 2 + 1.5:
                continue
            gap = lon - v.L / 2 - (c * o.L / 2 + s * o.W / 2)
            if gap < melhor:
                melhor, obstaculo = gap, o
        return melhor, obstaculo

    def zona_ocupada(self, zona, ignorar_familia=None):
        for o in self.veiculos:
            if o.rota.familia == ignorar_familia:
                continue
            if _retangulos_intersectam(o.bbox(), zona):
                return True
        return False

    def _intercalacao_livre(self, v):
        """'Dê a preferência': só entra na pista SE se não houver veículo na zona nem chegando em < 3 s."""
        x_ini, _, x_fim, _ = ZONA_INTERCALACAO_ALCA
        for o in self.veiculos:
            if o is v or o.rota.id != "SE_2":
                continue
            frente = o.x + o.L / 2
            traseira = o.x - o.L / 2
            if traseira < x_fim + 10 and frente > x_ini - 40:
                return False
            if frente <= x_ini - 40 and o.v > 1.0:
                tempo_chegada = ((x_ini - 40) - frente) / (o.v * PX_POR_METRO)
                if tempo_chegada < 3.0:
                    return False
        return True

    def _autorizacao(self, v, d_linha, livre, obstaculo, estado_sinal):
        rota = v.rota
        if rota.preferencia:
            return (True, None) if self._intercalacao_livre(v) else (False, "PREFERENCIA")

        estado = estado_sinal(rota.grupo_semaforico)
        if estado == "VERMELHO":
            return False, "VERMELHO"
        if estado == "AMARELO":
            d_m = max(0.0, d_linha) / PX_POR_METRO
            if d_m >= (v.v ** 2) / (2 * DECEL_CONFORTO):
                return False, "AMARELO"
        for zona in rota.zonas_conflito:
            if self.zona_ocupada(zona, ignorar_familia=rota.familia):
                return False, "CONFLITO"
        if rota.s_saida is not None and obstaculo is not None and obstaculo.v < 2.0:
            espaco_necessario = (rota.s_saida - v.s_frente) + v.L + v.gap_px
            if livre < espaco_necessario:
                return False, "SEM_ESPACO"
        return True, None

    # ------------------------------------------------------------------- dinâmica
    def _mover(self, v, dt, estado_sinal):
        livre, obstaculo = self.distancia_livre(v)
        restricao = livre - v.gap_px
        v.aguardando = None
        rota = v.rota
        if rota.s_parada is not None and v.s_frente <= rota.s_parada + 0.5:
            d_linha = rota.s_parada - v.s_frente
            pode, motivo = self._autorizacao(v, d_linha, livre, obstaculo, estado_sinal)
            if not pode:
                restricao = min(restricao, d_linha - 1.0)
                if d_linha < 30.0:
                    v.aguardando = motivo

        restricao_px = max(0.0, restricao)
        v_seguro = math.sqrt(2 * DECEL_CONFORTO * restricao_px / PX_POR_METRO)
        v_alvo = min(v.v + v.acel * dt, v.vmax, v_seguro)
        v_alvo = max(v_alvo, v.v - DECEL_MAXIMA * dt, 0.0)
        # Trava rígida anti-colisão: nunca avança além do espaço livre nem sobrepõe polígonos em curvas
        desloc_px = min(v_alvo * dt * PX_POR_METRO, restricao_px)
        if desloc_px > 0.0:
            s_ant, x_ant, y_ant, th_ant = v.s, v.x, v.y, v.theta
            v.s = s_ant + desloc_px
            v.x, v.y, v.theta = rota.posicao(v.s)
            poli_novo = v.poligono()
            bbox_novo = v.bbox()
            colidiu = False
            for o in self.veiculos:
                if o is v:
                    continue
                if _retangulos_intersectam(bbox_novo, o.bbox()) and poligonos_se_sobrepoem(
                    poli_novo, o.poligono(), folga=-1.0
                ):
                    colidiu = True
                    break
            if colidiu:
                desloc_px = 0.0
                v.s, v.x, v.y, v.theta = s_ant, x_ant, y_ant, th_ant

        v_real = desloc_px / PX_POR_METRO / dt if dt > 0 else 0.0

        desacel = (v.v - v_real) / dt if dt > 0 else 0.0
        if desacel > LIMIAR_FRENAGEM_BRUSCA and v.v > 2.0:
            v._t_frenagem = self.t
        v.frenagem_brusca = (self.t - v._t_frenagem) < 1.5

        v.v = v_real
        if v.parado:
            v.tempo_parado += dt

    def passo(self, dt, estado_sinal):
        """Avança a física em dt segundos. estado_sinal(grupo) -> 'VERDE' | 'AMARELO' | 'VERMELHO'."""
        self.t += dt
        self._gerar_veiculos(dt)
        for v in sorted(self.veiculos, key=lambda veic: -veic.s):
            self._mover(v, dt, estado_sinal)
        ativos = []
        for v in self.veiculos:
            if v.s - v.L / 2 > v.rota.comprimento:
                self.veiculos_concluidos += 1
            else:
                ativos.append(v)
        self.veiculos = ativos

    # ------------------------------------------------------------------ consultas
    def veiculos_na_roi(self, roi, familias):
        x1, y1, x2, y2 = roi
        return [
            v for v in self.veiculos
            if v.rota.familia in familias and x1 <= v.x <= x2 and y1 <= v.y <= y2
        ]

    def contar_sobreposicoes(self, folga=0.5):
        caixas = [(v, v.bbox()) for v in self.veiculos]
        total = 0
        for i in range(len(caixas)):
            vi, bi = caixas[i]
            for j in range(i + 1, len(caixas)):
                vj, bj = caixas[j]
                if not _retangulos_intersectam(bi, bj):
                    continue
                if poligonos_se_sobrepoem(vi.poligono(), vj.poligono(), folga):
                    total += 1
        return total

