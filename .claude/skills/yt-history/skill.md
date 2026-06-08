---
name: yt-history
description: Busca e exibe o histórico de vídeos assistidos no YouTube, mostrando a lista numerada no chat para o usuário escolher quais documentar. Use quando o usuário pedir para ver o histórico do YouTube, listar vídeos assistidos, ou como primeiro passo antes de importar para o vault.
---

# Skill: yt-history

Extrai o histórico de vídeos assistidos do YouTube e exibe a lista numerada no chat.

## Quando usar

Use quando o usuário pedir para:

- Ver o histórico de vídeos do YouTube
- Listar vídeos assistidos recentemente
- Como primeiro passo antes de importar vídeos para o vault

## Inputs

- **Quantidade de vídeos**: padrão 20 se não especificado. O usuário pode pedir "os últimos 10", "os últimos 50", "todos", etc.

## Processo

### 1. Navegar para o histórico do YouTube

Usar `mcp__claude-in-chrome__tabs_context_mcp` para verificar as abas abertas. Se `youtube.com/feed/history` já estiver aberta, usar essa aba. Caso contrário, criar uma nova aba e navegar para `https://www.youtube.com/feed/history`.

Aguardar 3 segundos para a página carregar completamente.

### 2. Extrair vídeos do `ytInitialData`

O YouTube armazena o histórico inicial no objeto `window.ytInitialData` usando o formato `lockupViewModel`. Executar este JavaScript e guardar o resultado em `window._ytHistory`:

```javascript
(function() {
  const data = window.ytInitialData;
  const contents = data?.contents?.twoColumnBrowseResultsRenderer
    ?.tabs?.[0]?.tabRenderer?.content?.sectionListRenderer?.contents;

  const seen = new Set();
  const videos = [];

  (contents || []).forEach(section => {
    (section?.itemSectionRenderer?.contents || []).forEach(item => {
      const lvm = item?.lockupViewModel;
      if (!lvm) return;
      const id = lvm.contentId;
      if (!id || seen.has(id)) return;
      seen.add(id);
      const title = lvm.metadata?.lockupMetadataViewModel?.title?.content || '';
      const rows = lvm.metadata?.lockupMetadataViewModel?.metadata
        ?.contentMetadataViewModel?.metadataRows || [];
      let channel = '';
      rows.forEach(row => {
        (row.metadataParts || []).forEach(part => {
          const text = part?.text?.content || '';
          if (text && !channel) channel = text;
        });
      });
      if (title) videos.push({ id, title, channel });
    });
  });

  const lastItem = contents?.[contents.length - 1];
  const token = lastItem?.continuationItemRenderer
    ?.continuationEndpoint?.continuationCommand?.token || null;
  const clientVersion = window.ytcfg?.data_?.INNERTUBE_CLIENT_VERSION;
  const visitorData = window.ytcfg?.data_?.VISITOR_DATA;

  window._ytHistory = { videos, token, clientVersion, visitorData };
  return 'count:' + videos.length + ' token:' + (token ? 'yes' : 'no');
})()
```

Se `videos` estiver vazio, a página não carregou — aguardar mais 2s e tentar novamente.

### 3. Paginar via InnerTube API (se precisar de mais vídeos)

Se o número de vídeos for menor que a quantidade solicitada e houver `token`:

```javascript
(async (token, clientVersion, visitorData) => {
  const resp = await fetch('/youtubei/v1/browse', {
    method: 'POST',
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      'X-Youtube-Client-Name': '1',
      'X-Youtube-Client-Version': clientVersion,
      'X-Youtube-Bootstrap-Logged-In': 'true',
    },
    body: JSON.stringify({
      context: { client: { clientName: 'WEB', clientVersion, visitorData, hl: 'pt', gl: 'BR' } },
      continuation: token
    })
  });
  const json = await resp.json();
  const contents = json.onResponseReceivedActions?.[0]
    ?.appendContinuationItemsAction?.continuationItems ||
    json.contents?.twoColumnBrowseResultsRenderer
    ?.tabs?.[0]?.tabRenderer?.content?.sectionListRenderer?.contents || [];

  const videos = [];
  const seen = new Set();
  contents.forEach(section => {
    (section?.itemSectionRenderer?.contents || []).forEach(item => {
      const lvm = item?.lockupViewModel;
      if (!lvm) return;
      const id = lvm.contentId;
      if (!id || seen.has(id)) return;
      seen.add(id);
      const title = lvm.metadata?.lockupMetadataViewModel?.title?.content || '';
      const rows = lvm.metadata?.lockupMetadataViewModel?.metadata
        ?.contentMetadataViewModel?.metadataRows || [];
      let channel = '';
      rows.forEach(row => {
        (row.metadataParts || []).forEach(part => {
          const text = part?.text?.content || '';
          if (text && !channel) channel = text;
        });
      });
      if (title) videos.push({ id, title, channel });
    });
  });

  const nextToken = contents[contents.length - 1]
    ?.continuationItemRenderer?.continuationEndpoint?.continuationCommand?.token || null;

  window._ytHistory.videos.push(...videos);
  window._ytHistory.token = nextToken;
  return 'added:' + videos.length + ' total:' + window._ytHistory.videos.length + ' nextToken:' + (nextToken ? 'yes' : 'no');
})(TOKEN, CLIENT_VERSION, VISITOR_DATA)
```

Repetir até ter vídeos suficientes ou `token` ser null. Fim do histórico: resposta contém `messageRenderer` com "Controle o que você assiste".

### 4. Exportar lista para arquivo temporário

Como o `javascript_tool` trunca respostas longas, usar `console.log` em chunks e ler via `read_console_messages`:

```javascript
const videos = window._ytHistory.videos;
const lines = videos.map((v,i) => `${i+1}|||${v.title.replace(/\|/g,'/')}|||${v.channel.replace(/\|/g,'/')}|||${v.id}`);
for (let i = 0; i < lines.length; i += 50) {
  console.log('__YT2__' + JSON.stringify(lines.slice(i, i+50)));
}
'logged ' + videos.length
```

Ler com `read_console_messages` (pattern: `__YT2__`) e parsear com Python, salvando em `/tmp/yt_history.tsv`:

```python
import json, re

with open('<arquivo_de_saida_do_console>') as f:
    data = json.load(f)

text = data[0]['text'] if isinstance(data, list) else data['text']
parts = text.split('__YT2__')[1:]

all_lines = []
for part in parts:
    bracket_depth = 0
    end = 0
    for i, c in enumerate(part):
        if c == '[': bracket_depth += 1
        elif c == ']':
            bracket_depth -= 1
            if bracket_depth == 0:
                end = i + 1
                break
    arr_str = part[:end]
    items = json.loads(arr_str)
    all_lines.extend(items)

with open('/tmp/yt_history.tsv', 'w') as f:
    f.write('\n'.join(all_lines))
```

### 5. Exibir tabela no chat

Ler `/tmp/yt_history.tsv` e exibir no chat como tabela markdown:

```
| # | Título | Canal |
|---|--------|-------|
| 1 | Every Hermes Concept explained for Normal People | Jack Roberts |
| 2 | Hermes Agent Masterclass: 1. Installation, Setup, Basic Commands | Tonbi's AI Garage |
...
```

Exibir até a quantidade solicitada. Informar o total encontrado.

## Observações importantes

- **`lockupViewModel` é o formato atual**: o YouTube migrou de `videoRenderer`. Não usar `videoRenderer`.
- **Autenticação via `credentials: include`**: necessário para a InnerTube API funcionar com a sessão do usuário.
- **Headers obrigatórios**: `X-Youtube-Client-Name: 1` e `X-Youtube-Client-Version` são necessários. Sem eles a API retorna "Watch history isn't viewable when signed out".
- **Sem paginação via scroll**: toda paginação é via API com token de continuação.
- **Separador `|||`**: usar `|||` como separador no TSV para evitar conflito com `|` em títulos.
- **O arquivo `/tmp/yt_history.tsv` fica disponível para a skill `yt-import`** usar na mesma sessão.
