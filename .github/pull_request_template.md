## Contexto

Descreva o problema e por que esta mudança é necessária.

## Mudanças

- Descreva objetivamente as alterações.

## Validação executada

Liste os comandos realmente executados e seus resultados. Não marque um gate sem
executá-lo na revisão atual.

- [ ] `ruff check .`
- [ ] `pytest --cov=ecommerce_analytics --cov-report=term-missing`
- [ ] `bandit -q -r src app.py -c pyproject.toml`
- [ ] `detect-secrets scan --all-files`
- [ ] `pip-audit --strict -r requirements.txt -r requirements-dev.txt`
- [ ] `python -m pip check`
- [ ] `python -m ecommerce_analytics.cli --small run-all` (quando aplicável)

## Impacto analítico

- Grão afetado:
- KPI/filtro afetado:
- Reconciliação Python/SQL/dashboard:
- Migração ou compatibilidade:

## Dados e segurança

- [ ] Usei somente dados sintéticos ou fixtures fictícias.
- [ ] Não incluí dados Olist/de terceiros, segredos, bancos ou caminhos pessoais.
- [ ] Revisei logs, notebooks, exportações e imagens adicionadas.

## Documentação

- [ ] Atualizei dicionários, README e changelog quando aplicável.
- [ ] Novas consultas têm pergunta, conceito e interpretação.
- [ ] Imagens são capturas reais do dashboard, não mockups.

## Limitações e revisão humana

Registre gates não executados, riscos conhecidos e verificações manuais restantes.
