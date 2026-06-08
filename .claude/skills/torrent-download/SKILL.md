---
name: torrent-download
description: Busca o torrent com mais seeders no Jackett pelo IMDB ID e adiciona pausado no Transmission. Use quando o usuário pedir para baixar um filme, adicionar um torrent, ou mencionar um imdbid para download.
---

# Skill: torrent-download

## Scripts disponíveis em `.claude/skills/torrent-download/`

- `jackett-search <imdbid>` → imprime o magnetUrl com mais seeders
- `transmission-add <magnetUrl>` → adiciona o torrent pausado no Transmission via RPC

## Fluxo

### 0. Verificar e iniciar serviços

Antes de qualquer coisa, verificar se Jackett e Transmission estão funcionais. Se não estiverem, iniciar e aguardar.

```bash
# Jackett
curl -s --max-time 5 http://localhost:9117 -o /dev/null -w '%{http_code}'
# esperado: 301 ou 200 — qualquer coisa diferente de 000 indica que está no ar

# Se offline:
brew services restart jackett
# Aguardar até responder (tentar por até 30s)
for i in $(seq 1 6); do
  sleep 5
  CODE=$(curl -s --max-time 5 http://localhost:9117 -o /dev/null -w '%{http_code}')
  [ "$CODE" != "000" ] && break
done

# Transmission
curl -s --max-time 5 http://localhost:9091/transmission/rpc -o /dev/null -w '%{http_code}'
# esperado: 409 (CSRF) — indica que está no ar

# Se offline:
open -a Transmission
# Aguardar até responder (tentar por até 30s)
for i in $(seq 1 6); do
  sleep 5
  CODE=$(curl -s --max-time 5 http://localhost:9091/transmission/rpc -o /dev/null -w '%{http_code}')
  [ "$CODE" != "000" ] && break
done
```

Só prosseguir após confirmar que ambos respondem. Se algum não subir após as tentativas, informar o usuário e parar.

### 1. Buscar o magnet link

```bash
.claude/skills/torrent-download/jackett-search <imdbid>
```

Erros possíveis (já tratados pelo script):
- Jackett offline → `erro: Jackett retornou HTTP ...`
- API key inválida → mesmo erro acima
- Nenhum resultado → `erro: nenhum resultado com magnetUrl encontrado`
- Todos com 0 seeders → aviso em stderr, mas continua
- XML inválido → `erro: resposta XML inválida`

### 2. Adicionar no Transmission pausado

```bash
.claude/skills/torrent-download/transmission-add "<magnet>"
```

Erros possíveis (já tratados pelo script):
- Transmission offline ou RPC desabilitado → `erro: não foi possível conectar`
- Magnet inválido → `erro: argumento não parece um magnet link válido`
- Torrent duplicado → informa `já existia: <nome>` sem falhar

### 3. Fluxo completo

```bash
MAGNET=$(.claude/skills/torrent-download/jackett-search <imdbid>) \
  && .claude/skills/torrent-download/transmission-add "$MAGNET"
```

## Saída esperada

```
adicionado: The.Usual.Suspects.1995.REMASTERED.1080p.BluRay...
```

ou

```
já existia: The.Usual.Suspects.1995.REMASTERED.1080p.BluRay...
```
