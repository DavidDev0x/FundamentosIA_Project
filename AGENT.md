# AGENT.md - Plataforma SMA de Trânsito Inteligente (Aracaju)

Este documento define o contexto operacional, arquitetura, modelagem de IA, conformidade com regras de trânsito e políticas estritas de qualidade e regressão de software para agentes autônomos e desenvolvedores atuando neste repositório.

---

## 1. Visão Geral do Sistema

- **Disciplina:** Fundamentos de Inteligência Artificial / Tópicos em IA
- **Problema:** Coordenação adaptativa de tráfego urbano em malha real (Aracaju/SE) e fiscalização inteligente em substituição a semáforos cegos de ciclo fixo.
- **Solução:** Sistema Multiagentes (SMA) cooperativo e preditivo acoplado à Visão Computacional (OpenCV) e validado no simulador microscópico **Eclipse SUMO (via TraCI)**.
- **Ponto Focal:** Cruzamento crítico e real da **Av. Pres. Tancredo Neves x R. João Ouro** (Aracaju/SE), modelado com canteiro central duplo, abertura semafórica e alça livre triangular de canalização.

---

## 2. Obediência às Regras de Trânsito (Conformidade CTB e Microssimulação)

Toda modelagem matemática, simulação no SUMO e algoritmo de visão computacional deve respeitar os seguintes princípios de trânsito:

1. **Respeito Irrestrito à Sinalização Semafórica:**
   - Veículos devem desacelerar e parar obrigatoriamente antes da linha de retenção durante o sinal **Vermelho** e **Amarelo de Transição**.
   - O avanço só é permitido na fase **Verde** ou sob escoamento seguro.
2. **Limites de Velocidade Regulamentares:**
   - Av. Beira Mar e Av. Tancredo Neves são vias arteriais urbanas com limite máximo regulamentado de **60 km/h** ($16.67\text{ m/s}$).
   - Qualquer velocidade medida acima de 60 km/h deve ser imediatamente sinalizada pela Visão Computacional como **Infração de Excesso de Velocidade**.
3. **Distância de Segurança e Car-Following (Gap Seguro):**
   - Distância física mínima entre veículos em fila parada: $\text{gap} \ge 1.0\text{ m}$ (motos) a $2.5\text{ m}$ (ônibus).
   - Em movimento, desaceleração suave sem colisões traseiras (tempo de reação seguro de 1.0 a 1.5s).
4. **Proibição de Bloqueio de Cruzamento:**
   - Nenhum veículo deve adentrar a área interna do cruzamento se a fila a jusante não permitir sua passagem completa (evitar travamento em grade/"gridlock").
5. **Comportamentos de Risco Monitorados:**
   - Aceleração ou frenagem brusca ($> 4.0\text{ m/s}^2$).
   - Manobras perigosas ou paradas em local proibido.

---

## 3. Arquitetura Limpa em Camadas (`src/`)

O projeto foi refatorado para o padrão oficial de produção (Clean Architecture / DDD), deixando de depender de pastas temporárias de check-in:

```
.
├── main.py                    # Ponto de entrada canônico unificado (CLI)
├── src/                       # Pacote oficial da aplicação
│   ├── dominio/               # Entidades de negócio puras, sem dependência externa
│   │   ├── entidades.py       # Via, TAMANHOS_VEICULOS, PERFIS_VEICULOS
│   │   ├── agentes.py         # Agentes Fiscais e Coordenadores (regras e trocas)
│   │   └── mundo_trafego.py   # Micromodelo físico, Car-Following, Colisão SAT
│   ├── visao/                 # Visão Computacional
│   │   └── detector_cv.py     # Câmeras OpenCV, ROI, Bounding Boxes, Anotação
│   ├── dados/                 # Infraestrutura de persistência e simulação
│   │   ├── sumo_adapter.py    # Adaptador TraCI + Eclipse SUMO
│   │   └── repositorio.py     # Leitura e escrita de CSVs e históricos
│   ├── aplicacao/             # Casos de uso e orquestração
│   │   ├── simulador_service.py # Pipeline completo de simulação
│   │   ├── gerador_dados.py   # Geração e limpeza de telemetria sintética
│   │   └── modelo_baseline.py # Modelo semafórico de ciclo fixo
│   └── apresentacao/          # Interfaces e visualização
│       ├── simulador_ao_vivo.py # Centro de Controle interativo (OpenCV ao vivo)
│       └── visualizador_dashboards.py # Gráficos estatísticos e comparativos
├── sumo_aracaju/              # Malha e configurações do Eclipse SUMO
│   ├── aracaju.nod.xml        # Coordenadas geográficas dos cruzamentos
│   ├── aracaju.edg.xml        # Capacidade das pistas e sentidos
│   ├── aracaju.rou.xml        # Rotas e veículos com porte físico real
│   ├── aracaju.sumocfg        # Configuração microscópica do SUMO
│   └── gui-settings.xml       # Parâmetros de câmera e delay visual
├── dados/                     # Resultados gerados (CSVs de log e imagens PNG)
├── docs/                      # Relatórios acadêmicos e documentação de arquitetura
├── tests/                     # Bateria de testes de regressão automatizados (pytest)
└── requirements.txt           # Dependências congeladas
```

---

## 4. Política Estrita de Testes de Regressão e Correção de Bugs

Para garantir que o código nunca se degrade e permaneça estável durante todo o semestre acadêmico:

### 4.1 Regra de Ouro Anti-Bug (TDD Corretivo)
> **Ao identificar, reproduzir ou relatar qualquer novo bug, o agente/desenvolvedor deve OBRIGATORIAMENTE criar pelo menos 1 teste automatizado específico antes ou junto da correção.**
- O novo teste deve comprovar a reprodução do bug e falhar sem a correção.
- Após a correção implementada, o teste deve passar com sucesso.
- O teste deve ser persistido na pasta `tests/` para garantir que o bug **nunca mais volte a ocorrer** em futuras alterações.

### 4.2 Testes de Regressão Obrigatórios
Antes de considerar qualquer tarefa finalizada, a suíte completa de testes de regressão deve ser executada com 100% de aprovação:
```powershell
& ".\.venv\Scripts\python.exe" -m pytest
```

---

## 5. Modelagem de Inteligência Artificial e Agentes

### 5.1 Ocupação Física em Metros vs Simples Contagem
Diferente de contadores simplórios de veículos, o sistema pondera a ocupação métrica da Região de Interesse (ROI):

| Tipo de Veículo | Comprimento Físico | Gap Mínimo | Ocupação Efetiva |
| :--- | :---: | :---: | :---: |
| **Moto** | 2.0 m | 1.0 m | 3.0 m |
| **Carro** | 4.5 m | 1.5 m | 6.0 m |
| **Caminhão** | 9.0 m | 2.0 m | 11.0 m |
| **Ônibus** | 12.0 m | 2.5 m | 14.5 m |

$$\text{Fila Física (m)} = \sum_{i=1}^{N} (\text{comprimento}_i + \text{gap}_i)$$

### 5.2 Tipologia dos Agentes
1. **Agente Fiscal Local (Reativo Baseado em Modelo):**
   - Monitora aproximações de sua interseção.
   - Computa taxa de ocupação física: $\text{Ocupação} = \frac{\text{Fila Física (m)}}{\text{Capacidade da Via (m)}}$.
   - Detecta infrações de trânsito em tempo real.
2. **Agente Coordenador Preditivo (Deliberativo em Grafo):**
   - Agrega as demandas dos fiscais conectados.
   - Prioriza a via arterial (Av. Pres. Tancredo Neves - Onda Verde) sem permitir colapso na transversal (R. João Ouro).
   - Aplica tempo de verde adaptativo com fase amarela de transição.

---

## 6. Comandos Canônicos para Agentes e Desenvolvedores

### 6.1 Execução do Centro de Controle Ao Vivo (OpenCV Interativo)
```powershell
& ".\.venv\Scripts\python.exe" "main.py" --ao-vivo
```
*(Permite ver os veículos andando, semáforos trocando e testar [M] para alternar entre SMA e Fixo)*.

### 6.2 Execução do Simulador Oficial Eclipse SUMO (GUI)
```powershell
# Modo TraCI integrado com Agentes IA:
& ".\.venv\Scripts\python.exe" "main.py" --gui

# Modo standalone do SUMO:
& ".\.venv\Scripts\sumo-gui.exe" ".\sumo_aracaju\aracaju.sumocfg"
```

### 6.3 Execução do Pipeline Completo (Geração de Gráficos e Relatórios)
```powershell
& ".\.venv\Scripts\python.exe" "main.py"
```

### 6.4 Validação de Qualidade e Regressão
```powershell
& ".\.venv\Scripts\python.exe" -m pytest
```

---

## 7. Diretrizes Finais de Desenvolvimento
- **Manter integridade arquitetural:** A pasta `src/camada_dominio/` não deve importar bibliotecas de infraestrutura (`cv2`, `traci`, `matplotlib`).
- **Preservar a performance do benchmark:** O SMA deve manter reduções de fila $\ge 80\%$ e de tempo de espera $\ge 85\%$ em relação ao ciclo fixo.
- **Rastreabilidade:** Todo bug reportado deve resultar em um teste em `tests/` associado.

