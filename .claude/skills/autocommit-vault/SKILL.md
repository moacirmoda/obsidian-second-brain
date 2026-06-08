---
name: autocommit-vault
description: Automatiza commits de backup do vault Obsidian separando dados e estrutura. Use quando precisar instalar, ajustar, rodar ou diagnosticar a automação de autocommit do second-brain.
---

# Autocommit do Vault

Skill para manter a automação de commits do vault Obsidian do usuário.

A automação separa mudanças em dois grupos:

1. Dados do vault: commit de backup com timestamp.
2. Estrutura do vault: commit separado com mensagem gerada por IA a partir do diff.
3. Sincronização com GitHub: `pull --rebase` antes do `push`, quando rodar com `--push`.

## Quando usar

Use quando o usuário pedir para:

- Configurar autocommit do vault
- Rodar commit automático das notas
- Ajustar a classificação de arquivos entre dados e estrutura
- Alterar o prompt da IA para mensagem de commit
- Instalar ou diagnosticar o job de `launchd`

## Arquivos da skill

```text
.claude/skills/autocommit-vault/
  SKILL.md
  scripts/
    autocommit-vault.py
    install-launchd.sh
  prompts/
    commit-estrutura.md
```

## Classificação de arquivos

### Dados do vault

São conteúdo do vault e entram em commit automático simples:

- Notas Markdown na raiz do vault: `*.md`
- `References/**`
- `Attachments/**`
- `Categorias/**`

Exceções: `AGENTS.md` e `CLAUDE.md` são estrutura, mesmo sendo Markdown na raiz.

Mensagem de dados:

```text
dados: atualiza notas do vault em YYYY-MM-DD HH:mm
```

### Estrutura do vault

São regras, modelos, automações e documentação operacional do vault:

- `Templates/**`
- `Bases/**`
- `docs/**`
- `scripts/**`
- `.claude/skills/**`
- `AGENTS.md`
- `CLAUDE.md`

Mensagem de estrutura:

```text
<tipo>: <descrição curta>
```

Tipos permitidos para estrutura:

- `feat` — novo script, template, base, skill ou capacidade nova
- `fix` — correção de comportamento, script, template ou regra existente
- `docs` — documentação
- `chore` — manutenção/configuração

A mensagem deve estar em português, em uma linha, sem ponto final.

## Regras de commit do vault

A automação deve seguir as mesmas regras registradas em `AGENTS.md`, mas esta skill também mantém a cópia operacional para que o próprio autocommit não dependa de procurar as regras em outro arquivo.

Regras gerais:

- Mensagens em português.
- Formato: `<tipo>: <descrição curta>`.
- Tipos do repo: `feat`, `fix`, `docs`, `dados`, `chore`.
- Descrição curta, sem ponto final.
- Separar sempre em commits distintos: um para estrutura (`feat`, `fix`, `docs`, `chore`) e outro para dados gerados (`dados`).

Aplicação nesta automação:

- Commits de dados usam sempre `dados: atualiza notas do vault em YYYY-MM-DD HH:mm`.
- Commits de estrutura nunca usam `dados`.
- A IA só pode escolher entre `feat`, `fix`, `docs` e `chore` para estrutura.
- Se a IA não devolver uma mensagem válida, usar `chore: atualiza estrutura do vault`.

## Como rodar manualmente

Na raiz do vault:

```bash
python3 .claude/skills/autocommit-vault/scripts/autocommit-vault.py --dry-run
python3 .claude/skills/autocommit-vault/scripts/autocommit-vault.py
python3 .claude/skills/autocommit-vault/scripts/autocommit-vault.py --push
```

Opções úteis:

```bash
--dry-run        Mostra o que seria commitado, sem alterar stage ou criar commit
--push           Após commitar, faz git pull --rebase e git push
--pull           Faz git pull --rebase sem exigir push
--remote         Define o remoto; padrão: origin
--branch         Define a branch; padrão: branch atual
--no-ai          Não chama IA; usa fallback para commit de estrutura
--allow-staged   Permite rodar mesmo se já houver mudanças staged manualmente
```

## Sincronização com GitHub

Quando rodar com `--push`, o script faz:

```bash
git pull --rebase origin <branch>
git push origin <branch>
```

A ordem é intencional:

1. Primeiro cria os commits locais de dados e estrutura.
2. Depois puxa mudanças remotas com rebase.
3. Por fim envia tudo para o GitHub.

Isso evita tentar fazer pull com notas locais ainda não commitadas. Se houver conflito no rebase, o script falha e deixa a resolução para intervenção manual.

Se não houver mudanças locais, `--push` ainda faz pull/rebase e push, para manter o repo local atualizado com mudanças feitas em outros lugares.

## Como a mensagem com IA é montada

O script lê `prompts/commit-estrutura.md` e preenche estes placeholders:

- `{{CHANGED_FILES}}`
- `{{DIFF_STAT}}`
- `{{DIFF}}`

Depois chama:

```bash
hermes chat -Q -q "$prompt"
```

A resposta é sanitizada e validada. Se não obedecer ao formato, o fallback é:

```text
chore: atualiza estrutura do vault
```

## Instalação via launchd

Para instalar o job a cada 30 minutos:

```bash
.claude/skills/autocommit-vault/scripts/install-launchd.sh
```

Para customizar o intervalo:

```bash
.claude/skills/autocommit-vault/scripts/install-launchd.sh 900
```

O argumento é em segundos. `900` = 15 minutos.

O instalador cria:

```text
~/Library/LaunchAgents/com.your-username.second-brain.autocommit-vault.plist
```

O LaunchAgent define `PATH` incluindo `/Users/you/.local/bin` para encontrar `hermes` e `GIT_TERMINAL_PROMPT=0` para evitar prompts invisíveis em execuções automáticas. Neste Mac, prefira remote HTTPS para este vault, porque `~/.ssh` é symlink para Google Drive/CloudStorage e o `launchd` pode falhar ao ler `known_hosts` por TCC/permissão.

Logs:

```text
/Users/you/Library/Logs/second-brain-autocommit-vault.out.log
/Users/you/Library/Logs/second-brain-autocommit-vault.err.log
```

## Cuidados

- Nunca misture dados e estrutura no mesmo commit.
- `Templates/**` é sempre estrutura.
- Se houver arquivo fora das regras, o script deixa como desconhecido e não commita automaticamente.
- Se já houver mudanças staged, o script aborta por padrão para não misturar trabalho manual com autocommit.
- Com `--push`, o script faz `pull --rebase` antes do `push`.
- Se o `pull --rebase` gerar conflito, pare e resolva manualmente; não force push.
- O script deve ser executado a partir de um repo Git do vault ou receber `--repo`.
- A IA só gera mensagem; ela não escolhe arquivos nem decide o que commitar.

## Diagnóstico quando o launchd não commita/sincroniza

Quando o usuário disser que o autocommit “não está funcionando”, verifique nesta ordem:

1. Estado e intervalo do job:

```bash
launchctl list | grep second-brain-autocommit-vault
/usr/libexec/PlistBuddy -c 'Print' ~/Library/LaunchAgents/com.your-username.second-brain.autocommit-vault.plist
```

2. Logs recentes:

```bash
tail -n 120 ~/Library/Logs/second-brain-autocommit-vault.out.log
tail -n 160 ~/Library/Logs/second-brain-autocommit-vault.err.log
```

3. Estado do Git e simulação manual:

```bash
git status --short
python3 .claude/skills/autocommit-vault/scripts/autocommit-vault.py --repo /path/to/your-vault --dry-run
```

Pitfall: o job pode estar rodando e criando commits locais, mas falhar depois no `git pull --rebase`/`git push`. Nesse caso o usuário percebe como “não funcionou” porque nada chegou ao GitHub, embora os commits locais possam existir.

Sinais típicos no `err.log`:

```text
hostkeys_find_by_key_hostfile: hostkeys_foreach failed for /Users/you/.ssh/known_hosts: Operation not permitted
ssh_askpass: exec(/usr/X11R6/bin/ssh-askpass): No such file or directory
Host key verification failed.
fatal: Could not read from remote repository.
```

Interpretação: `launchd` não está conseguindo validar/acessar o SSH do remoto GitHub. Possíveis correções: ajustar ambiente do LaunchAgent (`PATH`, `GIT_SSH_COMMAND`, `SSH_AUTH_SOCK`), dar permissão adequada ao processo para acessar `~/.ssh/known_hosts`, ou trocar o remote para HTTPS se fizer sentido.

Outro sinal comum:

```text
Aviso: falha ao gerar mensagem com IA; usando fallback. Erro: [Errno 2] No such file or directory: 'hermes'
```

Isso indica problema de `PATH` no ambiente do `launchd`; não bloqueia commits de dados e só faz commits de estrutura usarem o fallback. Corrigir o `PATH` do LaunchAgent se quiser mensagens de estrutura via Hermes.

## Referências operacionais

- `references/launchd-https-sync.md`: diagnóstico e correção para falhas de `launchd` no sync Git, incluindo ambiente do plist, remote HTTPS e sequência de verificação.

## Verificação

Depois de alterar a automação, rode:

```bash
python3 -m py_compile .claude/skills/autocommit-vault/scripts/autocommit-vault.py
python3 .claude/skills/autocommit-vault/scripts/autocommit-vault.py --dry-run
```

Se instalar no `launchd`, confirme:

```bash
launchctl list | grep second-brain-autocommit-vault
```
