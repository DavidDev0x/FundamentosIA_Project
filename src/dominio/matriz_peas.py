"""
Matriz PEAS formal dos 4 agentes do SMA (Russell e Norvig).

Performance, Environment, Actuators e Sensors são a especificação única
dos agentes que operam o cruzamento Av. Pres. Tancredo Neves x R. João Ouro.
A camada de domínio não importa OpenCV, TraCI nem Matplotlib.
"""

from dataclasses import dataclass
from typing import Dict, Mapping, Tuple


IDS_AGENTES_PEAS: Tuple[str, ...] = (
    "visao",
    "fiscal_tancredo",
    "fiscal_joao_ouro",
    "coordenador",
)


@dataclass(frozen=True)
class EspecificacaoPEAS:
    """Especificação PEAS de um agente."""

    id_agente: str
    nome: str
    performance: str
    environment: str
    actuators: str
    sensors: str

    def como_dict(self) -> Dict[str, str]:
        return {
            "id_agente": self.id_agente,
            "nome": self.nome,
            "performance": self.performance,
            "environment": self.environment,
            "actuators": self.actuators,
            "sensors": self.sensors,
        }


def _corta(texto: str, limite: int) -> str:
    texto = " ".join(texto.split())
    if len(texto) <= limite:
        return texto
    return texto[: limite - 1].rstrip() + "…"


MATRIZ_PEAS: Dict[str, EspecificacaoPEAS] = {
    "visao": EspecificacaoPEAS(
        id_agente="visao",
        nome="Agente de Visão Computacional",
        performance=(
            "Classificar o porte físico de cada veículo na ROI conforme o CTB "
            "e autuar excesso de velocidade acima de 60 km/h e frenagem brusca "
            "acima de 4,0 m/s², sem omitir veículo presente na cena."
        ),
        environment=(
            "Cruzamento Av. Pres. Tancredo Neves x R. João Ouro, com câmeras "
            "sobre as ROIs das pistas SE, NW e do acesso da João Ouro."
        ),
        actuators=(
            "Registro de autuação, anotação de bounding box e mensagem "
            "FIPA-ACL enviada ao agente fiscal."
        ),
        sensors=(
            "Identidade, tipo, comprimento em metros, velocidade em km/h e "
            "aceleração de cada veículo visível na cena."
        ),
    ),
    "fiscal_tancredo": EspecificacaoPEAS(
        id_agente="fiscal_tancredo",
        nome="Agente Fiscal 1 (Av. Tancredo Neves)",
        performance=(
            "Medir a fila física das seis faixas SE/NW em metros, a ocupação "
            "da capacidade de 280 m e a pressão arterial P1, e pedir onda verde "
            "quando a ocupação passar de 45%."
        ),
        environment=(
            "Avenida arterial Pres. Tancredo Neves, pista dupla com três faixas "
            "por sentido, limitada a 60 km/h e vinculada ao grupo semafórico principal."
        ),
        actuators=(
            "Pacote de pressão P1 e mensagem de alerta de fila ao coordenador "
            "pelo barramento FIPA-ACL."
        ),
        sensors=(
            "Veículos parados nas ROIs SE e NW, comprimento mais gap mínimo, "
            "tempo de espera e contagem de veículos na região."
        ),
    ),
    "fiscal_joao_ouro": EspecificacaoPEAS(
        id_agente="fiscal_joao_ouro",
        nome="Agente Fiscal 2 (R. João Ouro + Alça)",
        performance=(
            "Medir a fila semaforizada da travessia do canteiro, vigiar a alça "
            "livre e solicitar alívio quando a fila atingir 18 m ou a espera "
            "atingir 10 s."
        ),
        environment=(
            "Rua João Ouro no acesso ao canteiro central, com faixa semaforizada "
            "de travessia e alça triangular de conversão à direita sob dê a preferência. "
            "Capacidade monitorada de 100 m."
        ),
        actuators=(
            "Pacote de pressão transversal P2 e solicitação de alívio enviados "
            "ao coordenador."
        ),
        sensors=(
            "Veículos parados na ROI da João Ouro, veículos na alça livre, "
            "fila em metros e espera máxima."
        ),
    ),
    "coordenador": EspecificacaoPEAS(
        id_agente="coordenador",
        nome="Agente Coordenador Preditivo",
        performance=(
            "Arbitrar P1 contra P2, manter o verde mínimo de segurança, "
            "inserir 3 s de amarelo antes de trocar a fase e evitar o bloqueio "
            "do cruzamento, reduzindo fila e espera em relação ao ciclo fixo."
        ),
        environment=(
            "Malha semafórica do cruzamento, com grupos PRINCIPAL (Tancredo Neves) "
            "e TRANSVERSAL (João Ouro) e modos de controle SMA ou semáforo fixo."
        ),
        actuators=(
            "Comando de amarelo de segurança, abertura do verde do grupo escolhido "
            "e registro da intervenção semafórica."
        ),
        sensors=(
            "Mensagens de pressão P1 e P2 dos fiscais, tempo já decorrido na fase "
            "e estado atual do sinal."
        ),
    ),
}


def matriz_peas_formal() -> Tuple[EspecificacaoPEAS, ...]:
    """Devolve as quatro especificações na ordem operacional do painel."""
    return tuple(MATRIZ_PEAS[id_agente] for id_agente in IDS_AGENTES_PEAS)


def linha_painel_peas(spec: EspecificacaoPEAS) -> str:
    """Resumo de uma linha para o cartão do agente no centro de controle."""
    return (
        f"P:{_corta(spec.performance, 16)} | "
        f"E:{_corta(spec.environment, 14)} | "
        f"A:{_corta(spec.actuators, 14)} | "
        f"S:{_corta(spec.sensors, 14)}"
    )


def integrar_peas_na_telemetria(telemetria: Mapping[str, dict]) -> Mapping[str, dict]:
    """
    Liga a matriz formal ao estado exibido de cada agente.

    O papel operacional passa a ser a medida de desempenho (Performance)
    e o cartão recebe o resumo P/E/A/S.
    """
    faltantes = [id_agente for id_agente in IDS_AGENTES_PEAS if id_agente not in telemetria]
    if faltantes:
        raise KeyError(f"Telemetria sem os agentes PEAS: {', '.join(faltantes)}")

    for id_agente in IDS_AGENTES_PEAS:
        spec = MATRIZ_PEAS[id_agente]
        estado = telemetria[id_agente]
        estado["peas"] = spec.como_dict()
        estado["papel"] = spec.performance
        estado["peas_painel"] = linha_painel_peas(spec)
    return telemetria


def renderizar_matriz_peas_markdown() -> str:
    """Documentação Markdown gerada a partir da mesma matriz usada em execução."""
    linhas = [
        "# Matriz PEAS formal dos 4 agentes",
        "",
        "Especificação PEAS (Performance, Environment, Actuators, Sensors) do sistema "
        "multiagentes no cruzamento **Av. Pres. Tancredo Neves x R. João Ouro** "
        "(Aracaju/SE). O conteúdo deste documento é o mesmo objeto usado pelo "
        "centro de controle ao vivo e pelo comando `python main.py --peas`.",
        "",
        "| Agente | Performance | Environment | Actuators | Sensors |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    for spec in matriz_peas_formal():
        linhas.append(
            f"| **{spec.nome}** | {spec.performance} | {spec.environment} | "
            f"{spec.actuators} | {spec.sensors} |"
        )
    linhas.extend(
        [
            "",
            "## Como conferir",
            "",
            "```powershell",
            '& ".\\.venv\\Scripts\\python.exe" -m pytest tests/test_matriz_peas.py -q',
            '& ".\\.venv\\Scripts\\python.exe" "main.py" --peas',
            "```",
            "",
        ]
    )
    return "\n".join(linhas)


def renderizar_matriz_peas_texto() -> str:
    """Versão em texto puro para o terminal."""
    blocos = ["MATRIZ PEAS FORMAL — 4 AGENTES", ""]
    for indice, spec in enumerate(matriz_peas_formal(), start=1):
        blocos.extend(
            [
                f"{indice}. {spec.nome} ({spec.id_agente})",
                f"   Performance: {spec.performance}",
                f"   Environment: {spec.environment}",
                f"   Actuators:   {spec.actuators}",
                f"   Sensors:     {spec.sensors}",
                "",
            ]
        )
    return "\n".join(blocos)
