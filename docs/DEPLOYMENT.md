# Publicação do dashboard

## Streamlit Community Cloud sem banco externo

Selecione o repositório `Ordeeeep/lottery-intelligence`, a branch `main` e o arquivo `streamlit_app.py` na raiz. Use Python 3.12. Deixe Secrets vazio. O histórico público vem dos arquivos em `config/`. Cada sessão mantém seus próprios jogos em memória.

## Alternativa com PostgreSQL para acesso restrito

O painel grava jogos em um banco compartilhado. Proteja o acesso com autenticação externa e use um banco dedicado.

## Pré-requisitos

- repositório enviado para o GitHub;
- banco PostgreSQL gerenciado, acessível pela internet e com TLS;
- URL de conexão no formato
  `postgresql+psycopg://usuario:senha@host:5432/banco?sslmode=require`;
- migrações aplicadas antes de iniciar o dashboard.

O Streamlit Community Cloud não oferece um volume persistente para o banco. Não use SQLite nem
`data/lottery.db` como banco de produção: alterações podem desaparecer quando a aplicação reiniciar.

## Preparar o banco

Execute localmente, apontando para o PostgreSQL gerenciado:

```powershell
$env:LI_DATABASE_URL = "postgresql+psycopg://usuario:senha@host:5432/banco?sslmode=require"
pip install -e ".[dashboard]"
python -m alembic upgrade head
python scripts/seed.py
lottery-intel db stats
```

A carga inicial inclui quatro modalidades. Para atualizar o banco configurado, use
`lottery-intel collect --lottery mega-sena --sink database` e repita por modalidade.
O relatório do GitHub Actions é independente do banco do painel.

## Publicar no Streamlit Community Cloud

1. Abra <https://share.streamlit.io/> e entre com a conta que tem acesso ao repositório.
2. Selecione **Create app** e informe:
   - **Repository:** `Ordeeeep/lottery-intelligence`;
   - **Branch:** `main`;
   - **Main file path:** `app/dashboard/main.py`.
3. Em **Advanced settings**, selecione Python 3.12.
4. Em **Secrets**, adicione (o dashboard converte esses valores para as variáveis `LI_*`
   esperadas pela aplicação):

   ```toml
   LI_DATABASE_URL = "postgresql+psycopg://usuario:senha@host:5432/banco?sslmode=require"
   LI_ENVIRONMENT = "production"
   LI_LOG_FORMAT = "json"
   LI_CONFIG_DIR = "config/lotteries"
   ```

5. Clique em **Deploy** e aguarde a instalação das dependências.

O endereço gerado pelo Streamlit Cloud será a URL pública do site. Sem domínio próprio, não é
necessária nenhuma configuração adicional de DNS.

## Verificação após o deploy

Confirme na aplicação:

- as modalidades com dados aparecem no seletor;
- as seis páginas carregam sem erro;
- o aviso de aleatoriedade aparece;
- a página **Gerar jogos** consegue ler o histórico;
- os logs não exibem a senha do banco.

Se o dashboard iniciar sem modalidades, verifique primeiro `LI_DATABASE_URL`, a liberação de
conexões do provedor PostgreSQL e se `lottery-intel db init` e a coleta foram executados no banco
correto.

## Segurança e operação

- Use uma senha exclusiva e um usuário com apenas as permissões necessárias.
- Nunca comite `.streamlit/secrets.toml`, `.env` ou URLs contendo senha.
- O dashboard não possui autenticação; qualquer pessoa com a URL poderá consultar os dados e tentar
  gerar jogos.
- Para atualizar o catálogo, faça commit em `config/lotteries/`; o Streamlit Cloud redeploya após o
  push, conforme a configuração da aplicação.
