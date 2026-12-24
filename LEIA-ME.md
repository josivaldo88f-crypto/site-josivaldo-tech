# Site do Josivaldo Tech

Site estático em português com o passo a passo escrito dos vídeos do canal.
Um post por vídeo, com o vídeo incorporado e o tutorial em texto.

Não usa npm, não usa framework, não instala nada. É só Python 3 com a
biblioteca padrão. Você edita arquivos de texto, roda um comando e a pasta
`docs/` sai pronta para subir em qualquer hospedagem grátis.

---

## 1. Como gerar o site

Abra o terminal nesta pasta e rode:

```
python3 gerar.py
```

Ele apaga a pasta `docs/` e escreve tudo de novo. No fim aparece um resumo:
quantos posts saíram, quantos em cada tema e quantos endereços foram para o
`sitemap.xml`.

Para ver o site no computador antes de publicar:

```
python3 gerar.py --servir
```

Depois abra **http://localhost:8000** no navegador. Para parar, aperte
`Ctrl + C`.

---

## 2. Como publicar

O que vai para o ar é **só o conteúdo da pasta `docs/`**. Nada mais.

### Netlify (o mais fácil — arrastar e soltar)

1. Entre em [app.netlify.com/drop](https://app.netlify.com/drop).
2. Arraste a pasta `docs` para dentro da página.
3. Pronto, o site está no ar com um endereço provisório. Depois dá para ligar
   um domínio próprio em **Domain settings**.

Nas próximas vezes é o mesmo arrastar: o site antigo é substituído.

### Cloudflare Pages

1. Entre no painel da Cloudflare, em **Workers & Pages › Create › Pages ›
   Upload assets**.
2. Dê um nome ao projeto e envie a pasta `docs`.

### GitHub Pages

1. Crie um repositório e jogue **o conteúdo de dentro de `docs/`** na raiz
   dele (não a pasta `docs` em si).
2. No repositório, vá em **Settings › Pages** e aponte para a branch `main`,
   pasta `/ (root)`.

---

## 3. Depois de publicar: colocar o endereço do site

Hoje o campo `base_url`, em `conteudo/site.json`, está **vazio de propósito**:

```json
"base_url": "",
```

Vazio o site funciona normalmente e pode ser publicado — o `canonical` de cada
página sai como endereço relativo, que vale para qualquer domínio onde o site
estiver. O que falta é o `sitemap.xml`, que precisa de endereço absoluto e por
isso não é gerado enquanto esse campo estiver vazio (o gerador avisa isso na
tela toda vez que roda).

Então, assim que o site estiver no ar e você souber o endereço — seja o da
Netlify (`algumacoisa.netlify.app`), o do GitHub Pages
(`seuusuario.github.io/repositorio`) ou um domínio seu — faça assim:

1. Abra `conteudo/site.json` e ponha o endereço, **sem a barra no fim**:

   ```json
   "base_url": "https://o-endereco-de-verdade",
   ```

2. Rode `python3 gerar.py` de novo.
3. Publique o `docs/` outra vez.

Agora o `sitemap.xml` é gerado, o `robots.txt` aponta para ele e os canonicals
viram absolutos. **Nunca coloque aí um endereço que não é o seu**: é esse valor
que diz ao Google qual é o endereço oficial de cada página.

---

## 4. Como adicionar um post novo

### 4.1. Pegue os dados do vídeo

Você precisa de quatro coisas:

| O quê | Onde achar |
|---|---|
| **ID do vídeo** | está no endereço: `youtube.com/watch?v=`**`AR0Er0ZDYMw`** |
| **Título** | copie **exatamente** o título do vídeo, sem reescrever |
| **Data de publicação** | a data em que o vídeo foi publicado |
| **Duração em segundos** | a duração do vídeo convertida para segundos |

O título tem que ser copiado igual porque é ele que já ranqueia na busca do
YouTube. Mudar o título é jogar fora a palavra-chave que funciona.

### 4.2. Crie o arquivo

Crie um `.md` novo em `conteudo/posts/`. O nome do arquivo não aparece no
site — só serve para você se achar. Use um número na frente para manter os
arquivos em sequência (`11-codigo-tiktok.md`).

Copie este modelo:

```markdown
---
titulo: O Título Exato do Vídeo no YouTube (2026)
titulo_curto: Nome curto para a trilha de navegação
hub: starlink
ordem: 11
video_id: AR0Er0ZDYMw
publicado: 2026-11-18
duracao_segundos: 223
descricao_meta: Frase de 150 a 160 caracteres que responde a dúvida, escrita para aparecer no resultado do Google.
resumo: Uma frase curta que aparece na lista do hub e na home.
relacionados: [slug-de-um-post, slug-de-outro-post]
fonte: transcrição do vídeo
---

O primeiro parágrafo responde a pergunta já na primeira frase. Nada de
"neste artigo você vai aprender". O vídeo é colocado automaticamente logo
depois deste parágrafo.

## Passo a passo

1. Primeiro passo, uma ação concreta.
2. Segundo passo.

## Perguntas frequentes

### Uma pergunta que as pessoas realmente fazem?

A resposta, em um ou dois parágrafos.
```

### 4.3. Rode o gerador

```
python3 gerar.py
```

O endereço do post é montado sozinho a partir do título: ele tira o que está
entre parênteses e colchetes, tira o ano do fim, tira os acentos e junta com
hífen. "Como Cancelar Starlink pelo Celular (Pausar ou Cancelar) 2026" vira
`/starlink/como-cancelar-starlink-pelo-celular/`.

Se o endereço sair comprido demais, escreva o que você quer no campo `slug:`
do frontmatter e ele é usado no lugar.

---

## 5. O que cada campo do frontmatter faz

| Campo | Obrigatório | O que faz |
|---|---|---|
| `titulo` | sim | o título exato do vídeo. Vai para o JSON-LD |
| `titulo_display` | não | o que aparece como `<h1>` e `<title>`, quando precisa ser diferente do título do vídeo (para tirar um emoji, por exemplo). Se faltar, usa o `titulo` |
| `titulo_curto` | não | nome curto na trilha de navegação no topo |
| `slug` | não | endereço do post. Se faltar, sai do título |
| `hub` | sim | `starlink`, `tiktok`, `tutoriais` ou `compras` |
| `ordem` | não | desempate entre vídeos do mesmo dia (menor primeiro). A lista do hub segue a data em `publicado`, do mais novo para o mais antigo |
| `video_id` | sim | o ID do vídeo no YouTube |
| `publicado` | sim | `2026-11-18` ou `Nov 18, 2026` |
| `duracao_segundos` | sim | duração do vídeo em segundos |
| `descricao_meta` | sim | a meta description. De 150 a 160 caracteres |
| `resumo` | não | frase curta nas listas. Se faltar, usa a meta |
| `relacionados` | não | slugs de outros posts, para os links internos |
| `fonte` | não | de onde veio o conteúdo. Só para seu controle |
| `tipo` | não | escreva `analise` em post que é teste ou opinião, não tutorial. Assim o gerador não reclama de ele não ter passo a passo |

Se faltar um campo obrigatório, o gerador para e diz qual é. Se a meta
description estiver fora da faixa boa, ele avisa mas continua.

---

## 6. O que você pode escrever no texto do post

| Você escreve | Sai como |
|---|---|
| `## Título` | subtítulo (h2) |
| `### Título` | sub-subtítulo (h3) |
| `1. passo` | lista numerada |
| `- item` | lista com marcador |
| `**negrito**` | **negrito** |
| `` `menu` `` | nome de botão ou menu destacado |
| `[texto](/starlink/slug/)` | link |
| `> aviso` | caixa amarela de aviso |
| `@video: ID \| legenda` | um segundo vídeo no meio do post |

O primeiro vídeo entra sozinho, logo depois do primeiro parágrafo — você não
escreve nada para ele. O `@video:` serve só quando o post precisa de um segundo
vídeo mais abaixo, como no post dos itens grátis da Temu, que mostra a promoção
em um vídeo e o produto que chegou em outro.

Duas seções têm significado especial para o Google:

- **`## Passo a passo`** seguido de lista numerada vira o dado estruturado
  `HowTo`, que é o que faz o Google mostrar os passos no resultado.
- **`## Perguntas frequentes`** com perguntas em `###` vira `FAQPage`.

Escreva os títulos dessas duas seções exatamente assim, ou o dado
estruturado não é gerado.

---

## 7. A regra que não pode ser quebrada

**O passo a passo tem que vir do vídeo de verdade.**

Esses tutoriais são seguidos por gente de verdade. Um passo errado sobre
cancelar assinatura ou mudar plano custa dinheiro para quem leu. Se você não
tem certeza de um passo, não escreva: deixe um aviso visível no lugar, assim:

```
<!-- FALTA O PASSO A PASSO: não consegui a transcrição deste vídeo -->
```

Melhor um post incompleto do que um post com passo errado.

Valor de plano e nome de menu mudam. Por isso todo post mostra a data de
gravação do vídeo e, onde há preço, um aviso em caixa amarela dizendo que o
valor é o do dia da gravação.

---

## 8. Como adicionar um tema novo

Abra `conteudo/site.json` e acrescente um item na lista `hubs`:

```json
{
  "slug": "apps",
  "nome": "Apps",
  "titulo": "Título que aparece no h1 e no Google",
  "descricao": "Meta description da página do tema, 150 a 160 caracteres.",
  "resumo": "Uma linha curta, para o cartão na home."
}
```

Depois crie `conteudo/hubs/apps.md` com o texto de introdução do tema. Esse
arquivo é Markdown comum, sem frontmatter. A página do tema é criada mesmo
sem nenhum post dentro — ela só mostra um aviso de que os tutoriais estão
sendo escritos.

O tema novo entra sozinho no menu do topo, na home e no sitemap.

---

## 9. O que tem em cada pasta

```
gerar.py              o gerador. É só ele
conteudo/
  site.json           nome do site, endereço, canal e a lista de temas
  posts/*.md          um arquivo por post
  hubs/*.md           o texto de introdução de cada tema
temas/
  estilo.css          o visual do site
  video.js            faz o vídeo carregar só depois do clique
  favicon.svg         o ícone da aba
  capa.svg            a imagem que aparece quando alguém compartilha
docs/                 a saída. É isso que vai pro ar
```

A pasta `docs/` é apagada e refeita toda vez que você roda o gerador.
**Nunca edite nada dentro dela** — a próxima geração joga fora.

---

## 10. Privacidade e velocidade

O site não usa cookie, não tem analytics, não tem pop-up e não pede e-mail.

O vídeo não é carregado junto com a página: o que aparece é a miniatura, e o
player do YouTube só entra depois que a pessoa clica, pelo endereço
`youtube-nocookie.com`. É isso que deixa a página rápida e dispensa banner de
cookie. Se você um dia colocar analytics ou algum script de terceiro, aí
sim vai precisar rever essa parte.
