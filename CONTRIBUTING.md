# Como contribuir

Obrigado por considerar uma contribuição. O projeto é público, educacional e
reproduzível; toda mudança deve preservar a política de dados exclusivamente
sintéticos.

## Preparação

Requisitos: Git e Python 3.11, 3.12 ou 3.13.

```bash
python -m venv .venv
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

No PowerShell, ative o ambiente com:

```powershell
.\.venv\Scripts\Activate.ps1
```

Em shells POSIX:

```bash
source .venv/bin/activate
```

## Fluxo

1. crie uma branch curta a partir da versão atual;
2. faça mudanças pequenas e focadas;
3. inclua testes para regras observáveis;
4. atualize documentação e changelog quando necessário;
5. execute os gates locais;
6. abra um pull request usando o template.

Commits devem explicar intenção e impacto. Não inclua bancos, exportações,
ambientes virtuais ou arquivos gerados.

## Gates locais

```bash
ruff check .
pytest --cov=ecommerce_analytics --cov-report=term-missing
bandit -q -r src app.py -c pyproject.toml
detect-secrets scan --all-files
pip-audit --strict -r requirements.txt -r requirements-dev.txt
python -m pip check
```

O limite mínimo configurado para cobertura é aplicado pelo `pyproject.toml`.
Não declare um resultado de cobertura sem executar a suíte na revisão atual.

Para um smoke test reduzido:

```bash
python -m ecommerce_analytics.cli --small run-all
python -m ecommerce_analytics.cli inspect-db
```

## Mudanças em métricas

Alterar um KPI exige atualizar, no mesmo pull request:

- cálculo Python;
- SQL/views correspondentes;
- dashboard;
- `docs/kpi_dictionary.md`;
- medidas DAX, quando aplicável;
- testes de reconciliação.

Explique filtro, grão, numerador, denominador, unidade e tratamento de cancelados.
Não some médias ou percentuais persistidos.

## Mudanças em dados e qualidade

- use apenas dados gerados pelo projeto ou fixtures fictícias;
- não envie dados Olist ou qualquer dataset de terceiros;
- o adaptador Olist deve permanecer opcional;
- preserve a seed padrão `20250723`, salvo mudança versionada e justificada;
- problemas críticos devem continuar auditáveis na quarentena;
- novas regras precisam de `rule_id` estável, severidade e teste;
- uma correção automática precisa ser determinística e documentada.

## SQL

Consultas educacionais devem conter:

- pergunta de negócio;
- conceito SQL;
- interpretação esperada.

Use o grão correto e valide o arquivo completo contra o DuckDB gerado. Uma nova
view precisa ser idempotente e ter contrato documentado.

## Dashboard e documentação visual

Capturas devem vir do dashboard executado sobre a mesma seed documentada. Não
use mockups como se fossem resultados. Remova metadados ou caminhos locais antes
de versionar imagens.

## Pull request

O PR deve informar:

- problema resolvido;
- escopo e arquivos alterados;
- comandos executados e resultados observados;
- impacto em dados/KPIs;
- limitações ou verificações humanas restantes.

Uma contribuição não é considerada validada apenas porque o código foi escrito.
Relate gates como aprovados somente depois de executá-los.
