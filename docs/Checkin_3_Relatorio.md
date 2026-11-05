# Check-in 3: Plataforma SMA de Tráfego Inteligente com Visão Computacional e Eclipse SUMO

**Cruzamento Real Modelado:** Av. Pres. Tancredo Neves x R. João Ouro (Aracaju/SE)  
**Disciplina:** Introdução à Inteligência Artificial  

---

## 1. Resumo Executivo: O que mudou do Check-in 2 para o Check-in 3?

O **Check-in 2** foi uma entrega preliminar focada na concepção teórica do fluxo de dados e em modelos sintéticos abstratos em Pandas. 
O **Check-in 3** representa a concretização e evolução completa da plataforma, substituindo dados fictícios por **visão computacional real (OpenCV)**, **física microscópica industrial (Eclipse SUMO + TraCI)** e um **Centro de Controle interativo com Sistema Multiagentes (SMA)**.

### Matriz Comparativa: Check-in 2 vs. Check-in 3

| Critério / Módulo | Check-in 2 (Etapa Anterior) | Check-in 3 (Etapa Atual) |
| :--- | :--- | :--- |
| **Local de Estudo** | Cruzamentos genéricos hipotéticos (*"Node A/B/C"*, *"Beira Mar x Tancredo"*) | **Trecho crítico real de Aracaju/SE:** Av. Pres. Tancredo Neves x R. João Ouro com canteiro central e ilha triangular. |
| **Visão Computacional** | Inexistente (declarada como "etapa futura", apenas gerador sintético em CSV) | **Módulo OpenCV real:** Bounding boxes, classificação métrica por porte (CTB) e detecção de infrações (velocidade e frenagem). |
| **Simulação de Tráfego** | Estimativa estática em Pandas (capacidade fixa arbitrária de 15 veíc/min) | **Física microscópica real no Eclipse SUMO:** Modelo Krauss de car-following, tempos de perda e aceleração realistas. |
| **Atuação Semafórica** | Teórica/abstrata sem reajuste de semáforos em tempo de execução | **Atuação Adaptativa em Tempo Real:** Agentes comunicam-se via TraCI e operam os planos semafóricos dinamicamente. |
| **Redução de Fila (Métricas)**| Não havia medição física real comparável | **Comprovação experimental:** Redução de **~80% a 90%** na fila acumulada (de ~54-86m para ~4-7m) vs. Semáforo Fixo. |
| **Interface com Usuário** | Apenas tabelas de log e gráficos estáticos de linhas | **Centro de Controle Ao Vivo:** Renderização gráfica 60 FPS com telemetria dos 4 agentes e barramento FIPA-ACL na tela. |
| **Anti-Colisão / Física** | Sem modelo geométrico | **SAT (Separating Axis Theorem):** Detecção de colisão por polígonos orientados em curvas e travessias (zero sobreposições). |
| **Arquitetura de Software** | Scripts monolíticos soltos na pasta `checkin_2/` | **Arquitetura Limpa (Clean Architecture):** Separação estrita em camadas (`dominio`, `visao`, `dados`, `aplicacao`, `apresentacao`). |
| **Qualidade e Testes** | Poucos testes básicos | **26 testes automatizados (pytest):** 100% de cobertura de regressão contra bugs e conformidade com regras de trânsito. |
| **Persistência de Sessão** | Apenas sobrescrita de logs sintéticos | **Auditoria completa em CSV:** Telemetria segundo a segundo, mensagens FIPA e infrações autuadas gravadas em `dados/`. |

---

## 2. Detalhamento das Inovações do Check-in 3

### 2.1 Calibração com a Malha Real de Aracaju/SE
O trecho escolhido é o cruzamento da **Av. Pres. Tancredo Neves com a Rua João Ouro**:
- **Arterial Tancredo Neves:** Pista dupla com 3 faixas por sentido (Sudeste e Noroeste), separadas por um **canteiro central físico** com abertura semaforizada.
- **Rua João Ouro:** Acesso perpendicular com 2 faixas reguladas:
  - Faixa da esquerda com semáforo para transposição do canteiro e conversão à esquerda para a Tancredo Norte.
  - Faixa da direita com semáforo lateral e canalização por ilha triangular para conversão à direita na Tancredo Sul.

### 2.2 Camada de Visão Computacional (OpenCV)
Desenvolvida dentro do padrão da Arquitetura Limpa em `src/visao/detector_cv.py`:
- Identifica veículos por caixas delimitadoras (*bounding boxes*).
- Classifica o comprimento métrico real conforme as categorias do CTB:
  - **Moto:** 2.0 m
  - **Carro:** 4.5 m
  - **Caminhão:** 9.0 m
  - **Ônibus:** 12.0 m
- Detecta e registra automaticamente comportamentos de risco e infrações: excesso de velocidade (> 60 km/h) e frenagens bruscas (> 4.0 m/s²), desduplicando veículos por ID persistente.

### 2.3 Simulação Microscópica SUMO via TraCI
No Check-in 2, o baseline era apenas uma subtração aritmética arbitrária. No Check-in 3:
- A malha foi compilada nativamente pelo `netconvert` (`aracaju.net.xml`), respeitando as larguras de faixa, velocidades regulamentadas e lógica de fases semafóricas.
- O adaptador TraCI (`SumoTrafficAdapter`) conecta os agentes ao simulador, permitindo comparar rigorosamente:
  1. **Cenário Baseline (Semáforo Fixo):** Ciclos tradicionais de 25s / 25s.
  2. **Cenário SMA (Agentes Inteligentes):** Semáforo atuado por demanda em tempo real calculada pela pressão das vias.
- **Resultado:** Redução de ~80% a 90% na extensão física das filas e no tempo médio de espera dos veículos parados.

### 2.4 Centro de Controle Interativo e Barramento FIPA-ACL
A aplicação conta com um painel de monitoramento em tempo real a 60 FPS (`python main.py --ao-vivo`):
- **Visão dos Agentes:** Exibe o papel de cada agente na lateral da tela com medidores de pressão arterial, capacidade ocupada e fila em metros.
- **Barramento FIPA-ACL:** Linha de log ao vivo na parte inferior demonstrando as mensagens trocadas (*Percepção ➔ Mensagem ➔ Deliberação ➔ Ação*).
- **Semáforos Ativos:** Sinalização visual sincronizada nos semáforos da Tancredo e nos semáforos frontal e lateral da João Ouro.

### 2.5 Arquitetura Limpa e Política Anti-Bug
O código foi completamente reestruturado fora da pasta legada `checkin_2/`:
- `src/dominio/`: Entidades puras (`Via`, `Veiculo`, `MundoTrafego`, perfis de veículos CTB).
- `src/visao/`: Detecção OpenCV, ROIs de monitoramento e classificação de porte.
- `src/dados/`: Persistência em disco e adaptador SUMO/TraCI.
- `src/aplicacao/`: Casos de uso do sistema (`SimuladorService`).
- `src/apresentacao/`: Telas interativas e dashboards estatísticos.
- **26 Testes de Regressão Automatizados (`pytest`):** Garantem que regras do CTB, evasão de colisão SAT e gravação de arquivos nunca quebrem em alterações futuras.

---

## 3. Estrutura de Artefatos Gerados (`dados/`)

Ao final da execução das simulações, o sistema gera evidências científicas auditáveis:
1. `visao_computacional_aracaju.png`: Snapshot da câmera com detecção OpenCV e os 4 agentes.
2. `dashboard_sumo_comparativo.png`: Gráfico do SUMO comparando as curvas de fila e atraso do Baseline vs SMA.
3. `comparativo_baseline_vs_sma.csv`: Resumo quantitativo das métricas de desempenho.
4. `historico_sumo_traci.csv`: Telemetria segundo a segundo da física do Eclipse SUMO.
5. `telemetria_sessao_ao_vivo.csv`: Histórico da sessão interativa ao vivo.
6. `mensagens_agentes_ao_vivo.csv`: Registro de todas as comunicações FIPA trocadas pelos agentes.
7. `infracoes_detectadas_visao.csv`: Relatório de veículos autuados pela visão computacional.

