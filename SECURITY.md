# Política de segurança

## Versões suportadas

| Versão | Suporte |
|---|---|
| 1.x | sim |
| < 1.0 | não |

## Como reportar

Não abra uma issue pública para vulnerabilidades, segredos expostos ou risco de
privacidade. Use **GitHub → Security → Report a vulnerability** no repositório.
Se o recurso não estiver habilitado, contate o mantenedor por um canal privado
associado ao perfil do repositório.

Inclua:

- versão ou commit afetado;
- cenário e impacto;
- passos mínimos de reprodução;
- arquivos/componentes envolvidos;
- mitigação sugerida, se conhecida.

Não inclua credenciais, dados pessoais ou conteúdo de terceiros no relatório.
O recebimento deve ser confirmado assim que possível; prazo e divulgação serão
combinados de acordo com a severidade.

## Dados

O modo oficial usa dados sintéticos determinísticos. É proibido versionar:

- dados reais de clientes, empresas, pedidos ou endereços;
- arquivos do dataset Olist ou de qualquer terceiro;
- tokens, senhas, chaves, cookies ou arquivos `.env`;
- bancos DuckDB, logs ou exportações com origem não revisada.

O adaptador Olist somente lê arquivos que o usuário fornece localmente. O
projeto não baixa, redistribui nem licencia esses dados.

## Segredos e logs

- use `.env.example` apenas para nomes de configuração não secretos;
- mantenha `.env` e `.streamlit/secrets.toml` fora do Git;
- não registre payloads completos, identificadores pessoais ou caminhos do
  computador;
- sanitize mensagens exibidas ao usuário;
- revise screenshots e notebooks antes de publicar.

Se um segredo for commitado, remova-o do provedor e faça a rotação imediatamente;
apagar apenas o arquivo do último commit não torna o segredo seguro.

## Verificações

O projeto configura:

```bash
bandit -q -r src app.py -c pyproject.toml
detect-secrets scan --all-files
pip-audit --strict -r requirements.txt -r requirements-dev.txt
python -m pip check
```

Essas ferramentas reduzem risco, mas não substituem revisão. Resultados devem ser
reportados pela execução corrente; este documento não afirma que um gate passou.

## Dependências

Dependências são limitadas por faixas no `pyproject.toml`. Atualizações de
segurança devem:

1. revisar changelog e compatibilidade com Python 3.11–3.13;
2. executar testes e pipeline reduzido;
3. confirmar que exportações e dashboard continuam funcionais;
4. registrar a mudança no changelog.

## Escopo

Problemas em serviços externos, no dataset Olist ou em configurações pessoais
fora deste repositório não pertencem ao escopo. Ainda assim, uma integração
insegura causada pelo código deste projeto pode ser reportada.
