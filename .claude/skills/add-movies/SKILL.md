---
name: add-movies
description: Adiciona filmes ao vault Obsidian a partir de uma lista de títulos. Busca dados completos via OMDB API (título original, gêneros, diretores, elenco, nota IMDB, país, idioma, poster) e cria ou atualiza notas usando o template de Filmes. Use quando o usuário pedir para adicionar filmes, criar notas de filmes, ou importar uma lista de filmes para o vault.
---

# Skill: add-movies

## Setup

Scripts disponíveis em `.claude/skills/add-movies/`:
- `omdb-search "Título" [ano]` → lista candidatos: `imdbID\tTitle\tYear`
- `omdb-get ttXXXXXXX` → retorna os 9 campos necessários: `Campo=valor`

## Fluxo por filme (execute em paralelo para todos os filmes)

### 1. Normalizar entrada

Extraia título e ano (se presente): `^(.+?)\s*\((\d{4})\)$`

### 2. Buscar candidatos

```bash
omdb-search "Título" [ano]
```

Escolha o `imdbID` correto: prefira ano mais próximo ao hint → tipo `movie` → primeiro resultado.
Se nenhum candidato adequado, marque como `não encontrado`.

### 3. Verificar existência no vault

```bash
obsidian search properties imdbID VALOR
```

Se existir com todos os campos preenchidos (`gêneros`, `diretores`, `atores`, `capa`, `imdbID`, `nota no IMDB`, `ano de lançamento`, `idioma`, `país`), pule o filme.

### 4. Buscar detalhes + baixar poster + criar nota (em paralelo)

```bash
omdb-get IMDBID
curl -sL "POSTER_URL" -o "/path/to/your-vault/Attachments/FILENAME.jpg"
```

**Filename:** `TITULO_SANITIZADO (ANO)` — substituir `:` por ` -`, remover `/ \ ? * | " < >`

**Traduções EN→PT** (gêneros/países/idiomas não listados: manter em inglês):
```
Gêneros:  Action=Ação, Adventure=Aventura, Animation=Animação, Biography=Biografia,
          Comedy=Comédia, Documentary=Documentário, Fantasy=Fantasia, History=História,
          Horror=Terror, Music=Música, Mystery=Mistério, Sci-Fi=Ficção Científica,
          Sport=Esporte, War=Guerra  (Crime/Drama/Romance/Thriller/Musical/Western=igual)

Países:   United States=Estados Unidos, United Kingdom=Reino Unido, France=França,
          Italy=Itália, Germany=Alemanha, Spain=Espanha, Brazil=Brasil, Japan=Japão,
          South Korea=Coreia do Sul, Australia=Austrália, Canada=Canadá,
          Argentina=Argentina, Mexico=México, Portugal=Portugal, Sweden=Suécia,
          Denmark=Dinamarca, Norway=Noruega, Ireland=Irlanda, Romania=Romênia

Idiomas:  English=Inglês, French=Francês, Italian=Italiano, Spanish=Espanhol,
          German=Alemão, Japanese=Japonês, Korean=Coreano, Mandarin=Mandarim,
          Cantonese=Cantonês, Swedish=Sueco, Danish=Dinamarquês, Norwegian=Norueguês,
          Portuguese=Português, Romanian=Romeno
```

**Criar nota** (`obsidian create name="References/FILENAME" silent`) — todas as notas de filmes ficam em `References/`:
```yaml
---
categorias:
  - "[[Filmes]]"
gêneros:
  - "[[Gênero1]]"
diretores:
  - "[[Diretor]]"
atores:
  - "[[Ator1]]"
capa: "[[FILENAME.jpg]]"
nota:
imdbID: ttXXXXXXX
nota no IMDB: 7.5
ano de lançamento: 1994
data de adição: DATA_HOJE
data de término:
status: "[[0-aguardando início]]"
idioma: "[[Idioma]]"
país:
  - "[[País]]"
indicado por:
---
```

**Se a nota já existe:** ler com `obsidian read`, preservar `nota`, `status`, `data de adição`, `data de término`, `indicado por`, `categorias`; atualizar os demais campos de filme com `obsidian create ... overwrite`.

### 5. Relatório final

```
✓ X criadas / ✓ X atualizadas / ⏭ X puladas / ✗ X não encontradas

Ambiguidades: "Título" → tt1234567 (Título OMDB, ANO) — motivo
```
