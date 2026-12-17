# Política de segurança

## Versões suportadas

| Versão | Suporte |
| --- | --- |
| 1.x | ✅ correções de segurança |
| < 1.0 | ❌ sem suporte (versões de desenvolvimento) |

## Como reportar uma vulnerabilidade

**Não abra issue pública**: issues são indexadas e o problema fica exposto antes da correção.

Use o canal privado do GitHub:

1. Acesse <https://github.com/Ordeeeep/lottery-intelligence/security/advisories/new>
2. Descreva o problema, o impacto e como reproduzir
3. Se possível, inclua a versão (`lottery-intel --version`), o sistema e a configuração do banco

Se o canal de advisory não estiver disponível, abra uma issue **sem detalhes técnicos** pedindo um
contato privado.

### O que esperar

- Confirmação de recebimento em até **7 dias**
- Avaliação e correção conforme a gravidade; vulnerabilidades críticas têm prioridade
- Crédito público na release notes, se você quiser

Este é um projeto mantido por voluntários, sem programa de recompensa financeira.

## Escopo

Interessam especialmente:

- **Exposição de credenciais** em logs, mensagens de erro ou artefatos de CI
- **Injeção** em qualquer ponto onde dados externos (payload da Caixa) viram SQL, HTML ou comando
- **SSRF / abuso de requisições** no cliente HTTP (destino fixo, mas vale reportar bypass)
- **Execução de código** via configuração (YAML do catálogo, variáveis de ambiente)
- **Negação de serviço** causada pela coleta (ex.: ausência de limite de taxa)
- **Vazamento de dados** no dashboard (o banco é somente leitura para ele)

Fora de escopo:

- A aleatoriedade dos sorteios (não é vulnerabilidade)
- Cálculos estatísticos "não preverem" resultados (é o comportamento documentado e desejado)
- Ataques que exigem controle da máquina do usuário ou do runner do CI

## Boas práticas para quem usa

- Nunca comite `.env`: use variáveis de ambiente ou secrets do GitHub
- Rode o PostgreSQL com senha própria em produção; o `lottery`/`lottery` do compose é só para
  desenvolvimento
- Mantenha a imagem atualizada (`docker compose pull/build`)
- O dashboard não tem autenticação: não exponha a porta 8501 na internet aberta
