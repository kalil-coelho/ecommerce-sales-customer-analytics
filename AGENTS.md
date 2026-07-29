# Orientações para agentes

## Objetivo

Manter um projeto de portfólio reproduzível que demonstre engenharia e análise
de dados para e-commerce usando somente dados sintéticos. A pergunta central é
como compreender vendas, clientes, produtos, operação e experiência para apoiar
decisões.

## Arquitetura

Fluxo canônico:

```text
geração/entrada → Raw → qualidade/quarentena → Silver → Gold
→ DuckDB/views → Streamlit/notebook/exportações
```

Responsabilidades:

- `generators/` e `extractors/`: entrada;
- `transformers/`: limpeza e normalização;
- `quality/`: regras e quarentena;
- `modeling/`: dimensões e fatos;
- `metrics/` e `analytics/`: KPIs, RFM, cohorts, ABC e funil;
- `loaders/` e `dashboard/data.py`: DuckDB e consultas da aplicação;
- `dashboard/` e `app.py`: apresentação;
- `sql/`: contrato e análises;
- `docs/`: definições e decisões.

Não transforme notebook ou dashboard no motor do pipeline.

## Comandos

```bash
python -m pip install -e ".[dev]"
python -m ecommerce_analytics.cli --small run-all
python -m ecommerce_analytics.cli run-all
python -m ecommerce_analytics.cli validate
python -m ecommerce_analytics.cli inspect-db
streamlit run app.py
```

O modificador `--small` vem antes do subcomando.

## Testes e gates

```bash
ruff check .
pytest --cov=ecommerce_analytics --cov-report=term-missing
bandit -q -r src app.py -c pyproject.toml
detect-secrets scan --all-files
pip-audit --strict -r requirements.txt -r requirements-dev.txt
python -m pip check
```

Execute verificações proporcionais à mudança e depois os gates completos antes
da publicação. Nunca escreva “passou” sem resultado da execução atual.

## Padrões de implementação

- Python 3.11–3.13, type hints e funções pequenas;
- `pathlib` e caminhos relativos à raiz;
- responsabilidades separadas e nomes de negócio claros;
- erros com etapa, causa e ação de correção;
- logs sanitizados;
- DuckDB como banco padrão, sem servidor obrigatório;
- código e testes determinísticos;
- sem abstrações ou dependências sem uso concreto.

Preserve mudanças alheias no worktree. Não apague artefatos do usuário nem use
operações Git destrutivas.

## Dados sintéticos

- seed oficial: `20250723`;
- nenhum nome, endereço, cliente, vendedor ou pedido real;
- problemas de qualidade são intencionais e precisam continuar detectáveis;
- arquivos gerados ficam fora do Git;
- fixtures devem ser pequenas e explicitamente fictícias;
- o adaptador Olist é opcional, local e nunca baixa/distribui dados.

É proibido inserir dados reais, segredos ou caminhos pessoais no código,
documentação, logs, notebooks, banco ou imagens.

## Consistência de KPIs

`docs/kpi_dictionary.md` é o contrato semântico. Toda mudança de KPI deve manter
consistência entre:

1. cálculo Python;
2. SQL/views;
3. dashboard;
4. DAX;
5. testes;
6. documentação.

Declare grão, janela, filtro de cancelamento, numerador e denominador. Receita de
pedido vem de `fact_orders`; produto/categoria/vendedor usa
`fact_order_items`; pagamento usa `fact_payments`; avaliação usa
`fact_reviews`. Pré-agregue fatos filhos antes de cruzá-los.

## Segurança

- não leia nem publique credenciais;
- não faça download automático de datasets;
- não registre linhas completas de clientes;
- não exponha caminhos do computador;
- revise dependências e saídas geradas;
- siga `SECURITY.md` para divulgação responsável.

## Critérios para alterações

Uma mudança está pronta quando:

- resolve o escopo solicitado sem funcionalidade simulada;
- possui teste ou evidência verificável;
- preserva determinismo e execução offline da demo;
- não quebra schema, views, CLI, exportações ou dashboard;
- atualiza documentação afetada;
- não introduz dados reais, segredos ou arquivos gerados;
- registra limitações e gates ainda não executados.

## Orientação para agentes futuros

1. leia este arquivo e os dicionários antes de alterar métricas;
2. inspecione o schema real do DuckDB, não suponha nomes;
3. faça mudanças mínimas e use `apply_patch`;
4. execute o arquivo SQL completo quando alterar consultas;
5. use a configuração reduzida para iteração e a padrão para evidência final;
6. não preencha o relatório executivo com números inventados;
7. só gere screenshots do dashboard real;
8. informe claramente o que foi validado e o que permanece pendente.
