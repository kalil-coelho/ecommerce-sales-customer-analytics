# Auditoria de pré-publicação

Data da validação: **28/07/2026**.

## Decisão

**PRONTO PARA PUBLICAÇÃO: SIM**

A cópia definitiva está reproduzível, sem caminhos pessoais ou segredos no
conteúdo candidato ao Git, com dados gerados excluídos do versionamento e todos
os gates obrigatórios aprovados. Nenhum remoto foi criado e nenhum push,
deploy ou publicação foi realizado.

## Origem, destino e backup

| Item | Resultado |
|---|---|
| Origem selecionada | `<workspace-temporário>/outputs/ecommerce-sales-customer-analytics` |
| Destino definitivo | `<pasta-de-projetos>/ecommerce-sales-customer-analytics` |
| Última alteração observada na origem | 28/07/2026 15:31:51 |
| Arquivos copiados inicialmente | 227 |
| Estrutura aninhada incorreta | não encontrada |
| Backup | `ecommerce-sales-customer-analytics-pre-github-backup-20260728-1608.zip` |
| Conteúdo do backup | 227 arquivos, 14,10 MiB |
| Validação do backup | arquivo aberto e índice listado com sucesso |

O backup está fora da cópia definitiva. Foram excluídos do ZIP ambientes
virtuais, caches, cobertura, bytecode, logs e outros ZIPs. A pasta de origem foi
preservada.

## Evidência de versão

A origem escolhida era a única candidata que reunia as cinco auditorias
solicitadas e a versão mais recente do modelo:

- funil operacional: `FUNNEL_AUDIT.md`;
- experiência do cliente: `CUSTOMER_EXPERIENCE_AUDIT.md`;
- métricas financeiras: `FINANCIAL_METRICS_AUDIT.md`;
- semântica visual: `VISUAL_SEMANTICS_AUDIT.md`;
- qualidade dos dados: `DATA_QUALITY_PAGE_AUDIT.md`.

Ela também continha 241 testes aprovados, 22 views e a fonte canônica
`fact_data_quality_occurrences`, ausentes nas cópias anteriores examinadas.
Nenhum ZIP antigo foi usado como fonte.

## Higienização e conteúdo público

Foram encontradas quatro referências locais publicáveis: três caminhos
históricos em `PROJECT_STATUS.md` e uma URL de validação local em
`DASHBOARD_REDESIGN.md`. Todas foram generalizadas. A busca final por identidade
do usuário, diretórios pessoais, workspace temporário, URI de arquivo e
endereços locais resultou em zero achado no conteúdo candidato.

O `.gitignore` cobre:

- ambientes virtuais, caches, cobertura, metadados de IDE e bytecode;
- `.env`, segredos do Streamlit, logs, temporários, backups e ZIPs;
- Raw, Silver, Gold, quarentena, DuckDB e exportações reproduzíveis;
- relatórios tabulares e cobertura HTML gerados.

Nenhum código-fonte, teste, SQL, documentação, imagem do README, configuração
pública ou workflow de CI foi ignorado.

### Política de dados e artefatos

| Classe | Política |
|---|---|
| Código, SQL, testes e documentação | versionados |
| `.gitkeep` das camadas de dados | versionado |
| Dados Raw/Silver/Gold e quarentena | sintéticos, reproduzíveis e ignorados |
| Banco DuckDB | reproduzível e ignorado |
| CSVs do Power BI | reproduzíveis e ignorados |
| CSV/XLSX de relatórios | reproduzíveis e ignorados |
| Relatórios narrativos finais | versionados |
| Screenshots do README | versionados e recapturados do dashboard real |
| Ambientes, caches, logs e backups | ignorados |

Os artefatos permanecem disponíveis localmente após a validação, mas não serão
incluídos no commit.

## Arquivos grandes

Na cópia de execução foram observados:

- DuckDB: 24,26 MiB;
- detalhe de qualidade para Power BI: 21,04 MiB;
- demais CSVs/Parquets reproduzíveis: abaixo de 5 MiB cada.

Todos estão ignorados. Entre os 121 arquivos candidatos ao Git, nenhum excede
1 MiB; o maior é o notebook executado, com aproximadamente 0,11 MiB. Não há
arquivo candidato acima de 10, 50 ou 100 MiB. O conteúdo inicial estimado do
repositório é 1,33 MiB.

## Segurança, privacidade e licença

| Gate | Resultado |
|---|---|
| Busca textual complementar | nenhum segredo, e-mail pessoal, dado corporativo ou caminho pessoal |
| `detect-secrets` | zero achado |
| Bandit | aprovado; apenas avisos informativos sobre marcações `nosec` existentes |
| `pip-audit --strict` | nenhuma vulnerabilidade conhecida |
| `python -m pip check` | nenhuma dependência quebrada |
| Arquivos sensíveis candidatos | zero `.pem`, `.key`, `.pfx`, `.env`, banco, ZIP ou log |
| Dados | exclusivamente sintéticos e determinísticos |
| Metadados binários | nenhum binário candidato inadequado |
| Licença | MIT já existente, com autoria coletiva genérica |

As dependências principais usam licenças permissivas conhecidas (MIT, BSD,
Apache ou equivalentes) e não foi identificada incompatibilidade com a licença
MIT do projeto. Não foi encontrado código proprietário, planilha corporativa,
arquivo de cliente ou marca empresarial.

## Instalação e dependências

- Python: **3.12.10**;
- ambiente virtual novo criado na pasta definitiva;
- `pip` atualizado;
- instalação editável `python -m pip install -e ".[dev]"` concluída;
- dependências de execução e desenvolvimento permanecem separadas;
- nenhuma versão foi alterada indiscriminadamente;
- o escopo do Ruff foi ajustado para não analisar ambientes e artefatos
  reproduzíveis.

## Validação funcional

Execução final: `RUN_20260728T192828_3D2937B2`.

| Validação | Resultado |
|---|---:|
| Ruff lint | aprovado |
| Ruff format | 84 arquivos formatados |
| Pytest | 241 aprovados |
| Cobertura | 86,63% |
| Pipeline completo | aprovado em 34,10 s |
| Linhas Raw geradas | 56.140 |
| Linhas em quarentena | 17 |
| Regras de qualidade | 110 |
| Views consultáveis | 22/22 |
| Consultas SQL | 34/34 |
| Notebook | 13 células de código, zero erro |
| Links internos | zero quebrado |

O pipeline gerou dados, executou qualidade e quarentena, escreveu Silver e
Gold, construiu o modelo estrela, reconstruiu o DuckDB, criou as views e gerou
exportações e relatórios.

## Dashboard Streamlit

O servidor foi iniciado a partir da pasta definitiva e as dez rotas foram
carregadas integralmente:

1. Resumo executivo;
2. Vendas;
3. Clientes;
4. Cohorts e retenção;
5. Produtos e categorias;
6. Regiões e canais;
7. Operações e entregas;
8. Experiência do cliente;
9. Qualidade dos dados;
10. Pipeline.

Resultado: zero exceção, aviso de dados sintéticos presente nas dez páginas,
gráficos e tabelas renderizados. O download CSV filtrado da página de qualidade
foi acionado com sucesso. Filtros, estados vazios e serialização de downloads
também são cobertos pela suíte automatizada. Sete screenshots referenciados no
README foram recapturados do dashboard real e não incluem barra do navegador.
O servidor de validação foi encerrado ao final.

## Notebook, documentação e CI

- notebook executável a partir da raiz, sem caminho absoluto, segredo ou estado
  oculto;
- README contém arquitetura, métricas, instalação, pipeline, dashboard, testes,
  segurança, limitações, licença e política de dados;
- todos os links internos do README, documentos e imagens são relativos e
  válidos;
- relatórios das cinco auditorias foram classificados como técnicos e úteis
  para demonstrar reconciliação e governança;
- `PROJECT_STATUS.md` e `CHANGELOG.md` são públicos e úteis;
- não há documento interno inadequado entre os candidatos;
- CI faz checkout, configura Python 3.11–3.13, instala o projeto, executa pip
  check, Ruff, formatação, testes, cobertura, Bandit, detect-secrets e
  pip-audit;
- CI não usa segredo, caminho local, banco pré-existente, deploy ou publicação.

## Git

- repositório local inicializado;
- branch principal: `main`;
- nenhum remoto configurado;
- identidade Git local/global já estava disponível e não foi alterada;
- 121 arquivos aprovados para o primeiro commit;
- 26.817 arquivos locais ignorados, majoritariamente ambiente virtual e
  artefatos reproduzíveis;
- nenhum arquivo candidato acima de 1 MiB;
- a revisão de staging não encontrou segredo, ZIP, banco, cache, log ou dado
  real.

O primeiro commit pode ser criado com a identidade já configurada. Esta tarefa
não autoriza nem executa `git remote add`, `git push`, criação de repositório
remoto, release ou deploy.

## Alterações de preparação

- `.gitignore` ampliado;
- caminhos locais históricos generalizados;
- números de views, testes e cobertura atualizados;
- escopo de exclusão do Ruff corrigido;
- screenshots reais atualizados;
- notebook reexecutado;
- este relatório adicionado.

Nenhuma regra de negócio, dado sintético, métrica ou funcionalidade foi
alterada.

## Pendências humanas

Não há bloqueador técnico. Restam somente ações deliberadamente fora do escopo:

- escolher nome e descrição do repositório no GitHub;
- criar o repositório remoto;
- revisar a apresentação pública final;
- adicionar o remoto e executar o push quando desejado.
