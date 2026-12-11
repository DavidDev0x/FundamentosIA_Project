# Plataforma SMA de Trânsito Inteligente (Aracaju)

Projeto de Inteligência Artificial voltado à fiscalização virtual por Visão Computacional (OpenCV) e coordenação adaptativa de tráfego por Sistema Multiagentes (SMA), integrado e validado com o simulador microscópico **Eclipse SUMO (via TraCI)**.

**Malha Viária Modelada:** Cruzamento real da **Av. Pres. Tancredo Neves x R. João Ouro** (Aracaju/SE), contendo:
- Pistas duplicadas com 3 faixas por sentido na Av. Pres. Tancredo Neves;
- Canteiro central físico com abertura de transposição/retorno;
- Semáforo posicionado na abertura do canteiro;
- Ilha triangular de canalização com alça livre de conversão à direita para a R. João Ouro (com "Dê a preferência");
- Física com garantia de não-colisão e zero sobreposições (SAT de polígonos convexos).

---

## 🏛️ Arquitetura Limpa (`src/`)

```
├── main.py                     # CLI unificada do sistema
├── src/
│   ├── dominio/                # Entidades puras, regras de negócio e física
│   │   ├── entidades.py        # Via, TAMANHOS_VEICULOS, PERFIS_VEICULOS
│   │   ├── agentes.py          # Fiscais Locais e Coordenador Preditivo
│   │   └── mundo_trafego.py    # Micromodelo físico, Car-Following, Colisão SAT
│   ├── visao/                  # Visão Computacional
│   │   └── detector_cv.py      # Câmeras OpenCV, ROI, Bounding Boxes, Anotação
│   ├── dados/                  # Infraestrutura de dados e simulador
│   │   ├── sumo_adapter.py     # Integração TraCI + Eclipse SUMO
│   │   └── repositorio.py      # I/O de dados tabulares e históricos
│   ├── aplicacao/              # Casos de uso e orquestração
│   │   ├── simulador_service.py # Orquestrador do pipeline completo
│   │   ├── gerador_dados.py    # Geração sintética de telemetria
│   │   └── modelo_baseline.py  # Modelo semafórico de ciclo fixo
│   └── apresentacao/           # Interfaces com o usuário
│       ├── simulador_ao_vivo.py # Centro de Controle interativo (OpenCV ao vivo)
│       └── visualizador_dashboards.py # Dashboards e comparativos (Matplotlib)
├── sumo_aracaju/               # Malha e configurações do Eclipse SUMO
├── dados/                      # Gráficos PNG gerados e arquivos CSV de log
├── docs/                       # Relatórios e documentos técnicos
└── tests/                      # 26 testes automatizados (pytest)
```

---

## 🚀 Como Executar

### 1. Centro de Controle Interativo Ao Vivo (OpenCV na Tela)
Trânsito em movimento com 0 colisões, detecção por visão computacional, bounding boxes e painel detalhado de cada agente:
```powershell
& ".\.venv\Scripts\python.exe" "main.py" --ao-vivo
```
*Controles:*
- `[M]` Alternar entre SMA Adaptativo e Semáforo Fixo
- `[ESPAÇO]` Pausar / Continuar
- `[I]` Abrir o campo de demanda, digitar a quantidade (`40` ou `40v`) ou a taxa (`1.5x`) e confirmar com Enter
- `[+] / [-]` Ajustar a taxa de fluxo e voltar ao modo de taxa
- `[R]` Reiniciar simulação
- `[Q]` Sair

Também é possível informar a demanda ao abrir o centro de controle:
```powershell
& ".\.venv\Scripts\python.exe" "main.py" --ao-vivo --demanda 40v
& ".\.venv\Scripts\python.exe" -m pytest tests/test_entrada_demanda.py -q
```

### 2. Rodar o Pipeline Completo (Geração de Dashboards e Relatórios)
Processa a câmera OpenCV, roda o SMA em rede, executa o experimento no Eclipse SUMO e gera os gráficos:
```powershell
& ".\.venv\Scripts\python.exe" "main.py"
```

### 3. Abrir a Janela Oficial do Eclipse SUMO (GUI)
Acompanhar a simulação microscópica controlada pelos Agentes via TraCI:
```powershell
& ".\.venv\Scripts\python.exe" "main.py" --gui
```
Ou abrir o aplicativo SUMO diretamente:
```powershell
& ".\.venv\Scripts\sumo-gui.exe" ".\sumo_aracaju\aracaju.sumocfg"
```

### 4. Matriz PEAS formal dos 4 agentes
Imprime Performance, Environment, Actuators e Sensors da Visão Computacional, dos dois fiscais e do coordenador. A mesma matriz alimenta o painel ao vivo.
```powershell
& ".\.venv\Scripts\python.exe" "main.py" --peas
& ".\.venv\Scripts\python.exe" -m pytest tests/test_matriz_peas.py -q
```

### 5. Relatório e dashboard individual dos 4 agentes
Gera um CSV por agente (`relatorio_agente_*.csv`) e o gráfico `dashboard_agentes_individuais.png`, cada painel só com a métrica daquele agente.
```powershell
& ".\.venv\Scripts\python.exe" "main.py" --relatorio-agentes --segundos 8
& ".\.venv\Scripts\python.exe" -m pytest tests/test_relatorio_agentes.py -q
```

### 6. Rodar a Bateria de Testes Automatizados
```powershell
& ".\.venv\Scripts\python.exe" -m pytest
```

---

## 📊 Arquivos e Resultados Gerados (`dados/`)

1. `visao_computacional_aracaju.png`: Frame anotado pela câmera OpenCV com ROI, bounding boxes, tamanhos em metros e alertas de risco.
2. `dashboard_sumo_comparativo.png`: Comparativo real extraído do **SUMO via TraCI** comprovando a redução drástica de fila e tempo de espera do SMA vs Semáforo Fixo.
3. `comparativo_baseline_vs_sma.csv` e `historico_sumo_traci.csv`: Dados tabulares da física microscópica do SUMO.
4. `telemetria_sessao_ao_vivo.csv`: Histórico segundo a segundo gravado automaticamente da simulação ao vivo (filas em metros, ocupação, pressões P1/P2 e fases).
5. `mensagens_agentes_ao_vivo.csv`: Registro de todas as mensagens trocadas no barramento FIPA-ACL pelos 4 agentes.
6. `infracoes_detectadas_visao.csv`: Relatório de todas as autuações realizadas pela visão computacional (excesso de velocidade e frenagens bruscas).
