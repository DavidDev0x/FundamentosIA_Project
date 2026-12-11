# Matriz PEAS formal dos 4 agentes

Especificação PEAS (Performance, Environment, Actuators, Sensors) do sistema multiagentes no cruzamento **Av. Pres. Tancredo Neves x R. João Ouro** (Aracaju/SE). O conteúdo deste documento é o mesmo objeto usado pelo centro de controle ao vivo e pelo comando `python main.py --peas`.

| Agente | Performance | Environment | Actuators | Sensors |
| :--- | :--- | :--- | :--- | :--- |
| **Agente de Visão Computacional** | Classificar o porte físico de cada veículo na ROI conforme o CTB e autuar excesso de velocidade acima de 60 km/h e frenagem brusca acima de 4,0 m/s², sem omitir veículo presente na cena. | Cruzamento Av. Pres. Tancredo Neves x R. João Ouro, com câmeras sobre as ROIs das pistas SE, NW e do acesso da João Ouro. | Registro de autuação, anotação de bounding box e mensagem FIPA-ACL enviada ao agente fiscal. | Identidade, tipo, comprimento em metros, velocidade em km/h e aceleração de cada veículo visível na cena. |
| **Agente Fiscal 1 (Av. Tancredo Neves)** | Medir a fila física das seis faixas SE/NW em metros, a ocupação da capacidade de 280 m e a pressão arterial P1, e pedir onda verde quando a ocupação passar de 45%. | Avenida arterial Pres. Tancredo Neves, pista dupla com três faixas por sentido, limitada a 60 km/h e vinculada ao grupo semafórico principal. | Pacote de pressão P1 e mensagem de alerta de fila ao coordenador pelo barramento FIPA-ACL. | Veículos parados nas ROIs SE e NW, comprimento mais gap mínimo, tempo de espera e contagem de veículos na região. |
| **Agente Fiscal 2 (R. João Ouro + Alça)** | Medir a fila semaforizada da travessia do canteiro, vigiar a alça livre e solicitar alívio quando a fila atingir 18 m ou a espera atingir 10 s. | Rua João Ouro no acesso ao canteiro central, com faixa semaforizada de travessia e alça triangular de conversão à direita sob dê a preferência. Capacidade monitorada de 100 m. | Pacote de pressão transversal P2 e solicitação de alívio enviados ao coordenador. | Veículos parados na ROI da João Ouro, veículos na alça livre, fila em metros e espera máxima. |
| **Agente Coordenador Preditivo** | Arbitrar P1 contra P2, manter o verde mínimo de segurança, inserir 3 s de amarelo antes de trocar a fase e evitar o bloqueio do cruzamento, reduzindo fila e espera em relação ao ciclo fixo. | Malha semafórica do cruzamento, com grupos PRINCIPAL (Tancredo Neves) e TRANSVERSAL (João Ouro) e modos de controle SMA ou semáforo fixo. | Comando de amarelo de segurança, abertura do verde do grupo escolhido e registro da intervenção semafórica. | Mensagens de pressão P1 e P2 dos fiscais, tempo já decorrido na fase e estado atual do sinal. |

## Como conferir

```powershell
& ".\.venv\Scripts\python.exe" -m pytest tests/test_matriz_peas.py -q
& ".\.venv\Scripts\python.exe" "main.py" --peas
```
