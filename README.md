# Lottery Intelligence

[![CI](https://github.com/Ordeeeep/lottery-intelligence/actions/workflows/ci.yml/badge.svg)](https://github.com/Ordeeeep/lottery-intelligence/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-257443)](LICENSE)

Explore o histórico das loterias brasileiras, compare períodos e confira jogos contra sorteios anteriores. O painel em português vem com **15.078 concursos** e funciona localmente com SQLite. Após instalar as dependências, você pode explorar a base sem conexão com a internet.

![Visão geral do painel com os indicadores da modalidade selecionada](docs/images/dashboard-overview.png)

> Sorteios são eventos aleatórios. Frequências e atrasos não preveem os próximos resultados. Nenhum filtro ou modelo aumenta a probabilidade de acerto de uma combinação.

## Publicar no Streamlit Community Cloud

Use `streamlit_app.py` como arquivo principal. O modo público carrega o histórico sem banco externo e mantém os jogos de cada visitante apenas na sessão. [Guia de implantação](docs/DEPLOYMENT.md).

## Abrir no Windows

1. Instale o [Python](https://www.python.org/downloads/) 3.11 ou superior com o comando `python` disponível no terminal. Recomendamos o Python 3.12.
2. [Baixe o ZIP](https://github.com/Ordeeeep/lottery-intelligence/archive/refs/heads/main.zip) e extraia a pasta inteira.
3. Dê dois cliques em **Iniciar.cmd**. Na primeira execução, ele cria o ambiente virtual, instala as dependências e importa os sorteios. Aguarde a conclusão com a janela aberta.
4. Acesse [localhost:8502](http://localhost:8502). Para encerrar, pressione **Ctrl+C** no terminal.

## Instalar pelo terminal

```bash
git clone https://github.com/Ordeeeep/lottery-intelligence.git
cd lottery-intelligence
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dashboard]"
python iniciar.py
```

No PowerShell, após entrar na pasta do projeto, use `.\Iniciar.cmd` no lugar dos quatro últimos comandos. O inicializador sempre usa `data/lottery.db` e a porta 8502. Ele aplica as migrações e inclui somente os concursos ausentes. Seus jogos ficam no banco local. Para fazer backup, encerre o painel e copie esse arquivo.

## Explorar os sorteios

Escolha a modalidade e a janela de análise na barra lateral. Selecione **Tudo** para incluir o concurso 1. Experimente comparar os últimos 100 sorteios com o histórico completo.

| Modalidade | Primeiro sorteio | Último incluído | Concursos |
|---|---|---|---:|
| Mega-Sena | 11/03/1996 | 15/12/2026 | 3.099 |
| Lotofácil | 29/09/2003 | 16/12/2026 | 3.856 |
| Quina | 13/03/1994 | 16/12/2026 | 7.188 |
| Super Sete | 02/10/2020 | 16/12/2026 | 935 |

Em **Frequência**, compare ocorrências e valores esperados. **Atrasos**, **Distribuições** e **Períodos** mostram padrões históricos. Em **Gerar jogos**, escolha uma estratégia, defina restrições e clique em **Gerar e salvar**. Uma semente diferente de zero permite repetir o experimento com os mesmos dados e parâmetros.

O Super Sete permite dígitos iguais em colunas diferentes. A opção **Sem repetir dígitos no mesmo jogo** vem marcada e só afeta a geração. A conferência preserva a posição de cada coluna.

<details>
<summary>Ver telas de frequência e geração de jogos</summary>

![Gráfico de frequência das dezenas](docs/images/dashboard-frequency.png)
![Gerador de jogos e filtros](docs/images/dashboard-generator.png)

</details>

## Atualização automática

Ao abrir o painel, as modalidades já carregadas são verificadas em segundo plano. Use **Verificar resultados** para consultar novamente. A Mega-Sena, a Lotofácil e a Quina usam a API da Caixa. Se a consulta à Caixa falhar, o painel tenta a Loterias Caixa API e identifica o uso dessa fonte alternativa. O Super Sete usa esse espelho diretamente. Se uma fonte falhar, o histórico continua disponível e a próxima consulta retoma do último concurso gravado.

No Windows, os novos resultados ficam no banco local. No modo público do Streamlit, o servidor acrescenta os novos concursos em memória ao histórico do repositório. Após reiniciar, ele volta a consultar as fontes. Os jogos de cada visitante ficam somente na sessão. Para desativar a consulta ao abrir, defina `LI_AUTO_REFRESH=0` no ambiente.

## Coleta manual opcional

A [base incluída](config/history.csv.gz) é uma fotografia de 16/12/2026. O CSV compactado contém modalidade, concurso, data, fonte e números. Reúne resultados da [Caixa](https://loterias.caixa.gov.br/), [As Loterias](https://asloterias.com.br/), [Lotorama](https://lotorama.com.br/), Loterias Caixa API, Estado de Minas, PalpiGuru e Rio de Prêmios. Para conferir prêmios, consulte a Caixa.

Após a primeira inicialização, encerre o painel e execute na raiz do projeto. No PowerShell, use o Python do ambiente virtual diretamente.

```powershell
$env:LI_DATABASE_URL = "sqlite+pysqlite:///./data/lottery.db"
.\.venv\Scripts\python.exe -m lottery_intelligence.cli collect --lottery mega-sena --sink database
```

No macOS ou Linux, com o ambiente virtual ativo, execute

```bash
export LI_DATABASE_URL=sqlite+pysqlite:///./data/lottery.db
lottery-intel collect --lottery mega-sena --sink database
lottery-intel db stats
```

Substitua `mega-sena` por `lotofacil`, `quina` ou `super-sete`. Também é possível coletar `lotomania`, `dupla-sena`, `timemania` e `dia-de-sorte`. A primeira carga dessas quatro pode demorar. A coleta depende das fontes externas. Reinicie o painel para renovar o cache.

## Docker e PostgreSQL

Com o Docker Compose instalado, execute na raiz do repositório

```bash
docker compose up -d --build
docker compose logs -f migrate
```

Quando a importação terminar, abra [localhost:8501](http://localhost:8501). O PostgreSQL usa a porta local 5433 e o volume persistente `pgdata`. Essa base é independente do SQLite. Para atualizar uma modalidade e depois encerrar os serviços, use

```bash
docker compose exec dashboard lottery-intel collect --lottery quina --sink database
docker compose down
```

As credenciais padrão servem para uso local. O painel permite gravar jogos e não possui autenticação. Consulte o [guia de implantação](docs/DEPLOYMENT.md) antes de permitir acesso externo.

## Desenvolvimento

```bash
python -m pip install -e ".[dev,dashboard,ml]"
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy
```

Os testes padrão dispensam rede e PostgreSQL. A integração com PostgreSQL roda separadamente no [CI](.github/workflows/ci.yml). Os experimentos de aprendizado de máquina usam validação temporal e comparação com uma referência aleatória.

[Arquitetura](docs/ARCHITECTURE.md) · [Fontes](docs/DATA_SOURCES.md) · [Contribuir](CONTRIBUTING.md) · [Segurança](SECURITY.md) · [Histórico de versões](CHANGELOG.md) · [Licença MIT](LICENSE)
