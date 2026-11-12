# ADR 0001 — Layout `src/` e arquitetura em camadas

- **Status:** aceito
- **Data:** 2026-11-12
- **Contexto da etapa:** 1 e 2

## Contexto

O projeto nasce com seis áreas de responsabilidade distintas (coleta, persistência, estatística,
análise, geração, interface) e precisa continuar legível quando crescer — inclusive quando a
comunidade adicionar modalidades, fontes e estratégias.

A estrutura sugerida originalmente no briefing tinha `src/collectors/`, `src/database/`, etc. como
pacotes irmãos de nível superior, o que funciona, mas cria três problemas:

1. nomes de pacote genéricos (`models`, `statistics`) poluem o namespace de importação e colidem com
   bibliotecas conhecidas (`sklearn`'s `model_selection`, o módulo padrão `statistics`);
2. não há nome de pacote instalável: `import collectors` é ambíguo em um ambiente com outras libs;
3. a fronteira entre biblioteca e aplicação fica invisível.

## Decisão

1. **`src/` layout** com um único pacote instalável `lottery_intelligence`. Tudo que é biblioteca vive
   em `src/lottery_intelligence/`; a aplicação Streamlit vive em `app/`, fora do pacote.
2. **Camadas com direção única de dependência**: `domain` no centro, sem I/O; infraestrutura
   (`collectors`, `database`) dependendo do domínio; processamento (`statistics`, `analytics`,
   `generators`) dependendo de domínio e das abstrações de dados; `app`/`cli` no topo.
3. **Separação entre `statistics` e `analytics`**: `statistics` é estatística descritiva pura sobre
   um DataFrame; `analytics` orquestra, compara e contextualiza. A distinção evita a "camada de
   funções que fazem tudo".
4. **`domain` proibido de importar pandas, SQLAlchemy, requests ou Streamlit** — verificado por
   revisão e por um teste de guardrail que inspeciona os módulos carregados.

## Consequências

**Positivas**

- Regras de negócio testáveis em milissegundos, sem banco nem rede.
- Instalação limpa (`pip install lottery-intelligence`) sem colisão de nomes.
- Fronteira explícita entre biblioteca reutilizável e aplicação.

**Negativas**

- Um nível extra de diretório (`src/lottery_intelligence/`) em relação à estrutura sugerida.
- Exige disciplina de importação; violações precisam ser pegas em revisão e por teste.
- `python -m lottery_intelligence` só funciona instalado (ou com `PYTHONPATH=src`), o que é o
  comportamento esperado do layout `src/`.

## Alternativas consideradas

| Alternativa | Por que foi descartada |
| --- | --- |
| Pacotes irmãos em `src/` | Colisão de nomes e ausência de pacote instalável |
| Layout *flat* na raiz | Mistura código, config e dados; dificulta empacotamento |
| Monólito em um único módulo | Inviável para 8 modalidades e 6 áreas |

## Referências

- `docs/ARCHITECTURE.md` §2
- [ADR 0002](0002-catalogo-declarativo.md)
