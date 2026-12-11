"""
Camada de Domínio: Entidades puras e constantes de engenharia de tráfego.
"""

TAMANHOS_VEICULOS = {
    "Moto": 2.0,
    "Carro": 4.5,
    "Caminhao": 9.0,
    "Onibus": 12.0,
}

PERFIS_VEICULOS = {
    "Moto": {"largura_m": 0.9, "acel": 3.0, "gap_m": 1.0, "vmax_kmh": 55.0},
    "Carro": {"largura_m": 1.9, "acel": 2.5, "gap_m": 1.5, "vmax_kmh": 50.0},
    "Caminhao": {"largura_m": 2.5, "acel": 1.3, "gap_m": 2.0, "vmax_kmh": 42.0},
    "Onibus": {"largura_m": 2.6, "acel": 1.2, "gap_m": 2.5, "vmax_kmh": 42.0},
}


class Via:
    """
    Entidade que representa o espaço físico da rua e sua capacidade geométrica.
    """

    def __init__(self, nome: str, capacidade_metros: float):
        self.nome = nome
        self.capacidade_metros = float(capacidade_metros)
        self.fila_metros = 0.0
        self.demanda_futura_metros = 0.0

    @property
    def ocupacao_percentual(self) -> float:
        if self.capacidade_metros <= 0:
            return 0.0
        return min(100.0, round((self.fila_metros / self.capacidade_metros) * 100.0, 1))

    def __repr__(self) -> str:
        return f"Via('{self.nome}', capacidade={self.capacidade_metros}m, fila={self.fila_metros}m)"

