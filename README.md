# Fábrica 360 — Eficiência Industrial (OEE)

Solução analítica end-to-end para monitoramento de eficiência global de equipamentos (**OEE**), diagnóstico de gargalos operacionais e quantificação financeira de perdas por paradas e refugo em ambiente fabril.

---

## 1. Contexto e Premissas de Negócio

Na gestão industrial, acompanhar apenas o volume produzido mascara perdas ocultas de capacidade instalada, microparadas, setups demorados e retrabalho por turno. Este projeto estrutura a leitura operacional da planta de **janeiro a novembro de 2026** (base simulada com regras reais de Engenharia de Produção) para responder onde a fábrica perde eficiência e qual o impacto financeiro direto dessas perdas.

* **Cálculo de OEE:** $\text{OEE} = \text{Disponibilidade} \times \text{Performance} \times \text{Qualidade}$
* **Premissa Financeira de Indisponibilidade:** Cada hora de máquina parada representa um custo operacional de **R$ 850,00** (`custo_parada`), somado ao custo direto de desperdício de material (`custo_refugo`).

---

## 2. Arquitetura e Fluxo de Dados

```text
[Python: criar_oee_portfolio.py] ──► [SQL: SQLite / Views Analíticas] ──► [Tableau: oee.twb]
```

1. **Geração e Engenharia de Dados (`Python`):** O script `python/criar_oee_portfolio.py` simula apontamentos diários de produção e ocorrências de parada entre linhas, turnos, categorias de produto e equipamentos, gerando as bases `producao.csv` e `paradas.csv`.
2. **Modelagem e Regras Analíticas (`SQL / Tableau`):** Estruturação das visões em SQLite e separação entre apontamentos de operação (`producao`) e eventos de indisponibilidade (`paradas`), com flags de classificação de gargalo (`destaque` e `destaque_turno`) para destacar automaticamente ativos e turnos críticos nos visuais.
3. **Camada de Visualização (`Tableau`):** Pasta de trabalho `tableau/oee.twb` estruturada em três painéis navegáveis com foco em leitura executiva e diagnóstico de causa raiz.

---

## 3. Estrutura das Bases e Métricas Calculadas

### Tabelas do Modelo
* **`producao` (`dados/producao.csv`):** Granularidade diária por linha, equipamento, turno e categoria. Contém `horas_planejadas`, `horas_operando`, `capacidade`, `produzido`, `bom`, `refugo`, `custo_refugo` e indicadores de classificação (`destaque`, `destaque_turno`).
* **`paradas` (`dados/paradas.csv`):** Registro de eventos de parada por linha, equipamento e turno, detalhando `motivo`, `tipo` (planejada vs. não planejada), `horas`, `ocorrencias` e `custo_parada`.

### Campos Calculados no Tableau
Todas as taxas são calculadas por agregação ponderada para evitar distorções de média simples entre turnos ou equipamentos de capacidades distintas:

```tableau
// Disponibilidade
SUM([horas_operando]) / SUM([horas_planejadas])

// Performance
SUM([produzido]) / SUM([capacidade])

// Qualidade
SUM([bom]) / SUM([produzido])

// OEE Global
(SUM([horas_operando]) / SUM([horas_planejadas])) 
* (SUM([produzido]) / SUM([capacidade])) 
* (SUM([bom]) / SUM([produzido]))
```

---

## 4. Estrutura do Dashboard e Diagnósticos

### Página 1 — Visão Geral do OEE
Consolida os quatro indicadores centrais da planta (**OEE Global**, **Disponibilidade**, **Performance** e **Qualidade**), a evolução mensal de janeiro a novembro de 2026 e o ranking por equipamento e turno.

![Visão Geral do OEE](imagens/visao-geral.png)

### Página 2 — Perdas por Parada
Detalha o impacto financeiro (**Custo das Paradas em R$**), o volume de **Horas Paradas** e o **Número de Ocorrências**, cruzando motivos de parada, equipamentos, natureza da parada (`tipo`) e turnos.

![Perdas por Parada](imagens/paradas.png)

### Página 3 — Qualidade e Refugo
Monitora o **Custo do Refugo (R$)**, o volume de **Unidades Refugadas** e a taxa de **Qualidade**, desdobrando as perdas por categoria de produto, turno, equipamento e mês.

![Qualidade e Refugo](imagens/qualidade.png)

---

## 5. Principais Conclusões e Recomendações Operacionais

O cruzamento dos indicadores de operação, paradas e refugo evidencia que as perdas da planta não estão distribuídas de forma uniforme, concentrando-se em três frentes acionáveis:

1. **Restrição de Capacidade nas Envasadoras (Gargalo de Linha):**
   * **Achado:** As envasadoras operam com **OEE médio de 82,8%**, uma queda de **3,4 pontos percentuais** em relação à média de **86,2%** dos demais equipamentos da fábrica, puxando para baixo a vazão global da linha e concentrando o maior custo de indisponibilidade.
   * **Ação Recomendada:** Priorizar planos de manutenção preventiva e balanceamento de ciclo especificamente nas envasadoras, uma vez que ganhos em equipamentos não gargalo não aumentam a entrega final da planta.

2. **Alta Penalidade por Setup e Troca de Produto:**
   * **Achado:** O motivo **setup e troca de produto** responde por **29,6% de todas as horas paradas** no período, gerando impacto direto de R$ 850,00 por hora improdutiva e reduzindo o pilar de Disponibilidade.
   * **Ação Recomendada:** Aplicar metodologia **SMED (Troca Rápida de Ferramentas)** para converter atividades internas de setup em externas e revisar o sequenciamento do PCP (agrupamento de lotes por família/categoria) para reduzir o número de trocas por turno.

3. **Queda de Qualidade e Aumento de Refugo no 3º Turno:**
   * **Achado:** O **3º turno** apresenta o menor índice de qualidade da operação (**98,0%**), elevando o descarte de unidades (`refugo`) e o desperdício direto de insumos (`custo_refugo`).
   * **Ação Recomendada:** Reforçar a padronização operacional (POP), inspeção de início de lote e suporte técnico no turno noturno, além de auditar variações de regulagem de máquina na passagem do 2º para o 3º turno.

---

## 6. Como Executar Localmente

1. Clone o repositório e execute o script de geração das bases:
   ```bash
   python python/criar_oee_portfolio.py
   ```
2. Abra o arquivo `tableau/oee.twb` no **Tableau Desktop** ou **Tableau Public**.
3. Caso o Tableau solicite o caminho dos arquivos de dados, aponte as conexões `producao` e `paradas` para a pasta local `dados/`.

---

## 7. Estrutura do Repositório

```text
├── dados/
│   ├── producao.csv               # Base consolidada de produção, capacidade e refugo
│   └── paradas.csv                # Base de ocorrências, motivos e custos de parada
├── imagens/
│   ├── visao-geral.png            # Print da Página 1 (Visão Geral do OEE)
│   ├── paradas.png                # Print da Página 2 (Perdas por Parada)
│   └── qualidade.png              # Print da Página 3 (Qualidade e Refugo)
├── python/
│   └── criar_oee_portfolio.py     # Pipeline de geração e tratamento das bases
├── sql/                           # Scripts e consultas de modelagem (SQLite)
├── tableau/
│   └── oee.twb                    # Pasta de trabalho do Tableau (XML/Dashboards)
└── README.md
```
