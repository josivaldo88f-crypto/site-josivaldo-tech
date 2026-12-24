#!/usr/bin/env python3
"""Gerador do site do Josivaldo Tech.

Lê os arquivos de `conteudo/` e escreve o site pronto em `docs/`.
Só usa a biblioteca padrão do Python 3. Não instala nada.

Uso:
    python3 gerar.py
    python3 gerar.py --servir      (gera e abre um servidor local em http://localhost:8000)
"""

import html
import json
import os
from urllib.parse import urlparse
import re
import shutil
import sys
import unicodedata
from datetime import datetime, timezone

RAIZ = os.path.dirname(os.path.abspath(__file__))
CONTEUDO = os.path.join(RAIZ, "conteudo")
TEMAS = os.path.join(RAIZ, "temas")
DIST = os.path.join(RAIZ, "docs")


# ---------------------------------------------------------------- utilidades

def slugificar(texto):
    """Transforma um título em slug: sem acento, minúsculo, com hífen."""
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = texto.lower()
    texto = texto.replace("&", " e ")
    texto = re.sub(r"[^a-z0-9]+", "-", texto)
    return texto.strip("-")


def slug_do_titulo(titulo):
    """Slug curto: tira o que está entre parênteses/colchetes e o ano no fim."""
    limpo = re.sub(r"\([^)]*\)", " ", titulo)
    limpo = re.sub(r"\[[^\]]*\]", " ", limpo)
    limpo = re.sub(r"\b20\d\d\b\s*$", " ", limpo.strip())
    return slugificar(limpo)


def iso_duracao(segundos):
    """Segundos -> duração ISO 8601 (PT4M11S), como o Google espera."""
    segundos = int(segundos)
    h, resto = divmod(segundos, 3600)
    m, s = divmod(resto, 60)
    saida = "PT"
    if h:
        saida += "%dH" % h
    if m:
        saida += "%dM" % m
    if s or not (h or m):
        saida += "%dS" % s
    return saida


MESES = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
         "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}
MESES_PT = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
            "agosto", "setembro", "outubro", "novembro", "dezembro"]


def ler_data(valor):
    """Aceita '2026-11-18' ou 'Nov 18, 2026' e devolve um date."""
    valor = valor.strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", valor)
    if m:
        return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)),
                        tzinfo=timezone.utc).date()
    m = re.match(r"^([A-Za-z]{3})\w*\s+(\d{1,2}),\s*(\d{4})$", valor)
    if m:
        return datetime(int(m.group(3)), MESES[m.group(1).title()], int(m.group(2)),
                        tzinfo=timezone.utc).date()
    raise ValueError("data que não entendi: %r" % valor)


def data_por_extenso(d):
    return "%d de %s de %d" % (d.day, MESES_PT[d.month - 1], d.year)


def e(texto):
    """Escapa para HTML."""
    return html.escape(str(texto), quote=True)


# Preenchido por main() a partir de base_url: o pedaço de caminho em que o site
# é servido, quando ele não fica na raiz do domínio. No GitHub Pages de um
# repositório comum o endereço é usuario.github.io/NOME-DO-REPO, e aí todo link
# que começa com / precisa desse prefixo, senão aponta para fora do site.
PREFIXO = ""


def aplicar_prefixo(html):
    """Põe o prefixo em todo href/src que começa com / (links internos).

    Endereços absolutos (https://...) e âncoras (#) não são tocados, e o
    canonical continua saindo com o domínio inteiro, sem prefixo dobrado.
    """
    if not PREFIXO:
        return html
    for atributo in ("href", "src"):
        html = re.sub(r'%s="/(?!/)' % atributo,
                      '%s="%s/' % (atributo, PREFIXO), html)
    return html


def escrever(caminho_relativo, conteudo):
    destino = os.path.join(DIST, caminho_relativo)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    if caminho_relativo.endswith(".html"):
        conteudo = aplicar_prefixo(conteudo)
    with open(destino, "w", encoding="utf-8") as f:
        f.write(conteudo)
    return destino


# ------------------------------------------------------------- frontmatter

def ler_frontmatter(texto):
    """Lê o bloco entre --- no começo do arquivo. Formato: chave: valor.

    Valores entre colchetes viram lista: relacionados: [a, b, c]
    Aspas no começo e no fim do valor são tiradas — use-as quando o título
    tiver dois-pontos: titulo: "Starlink: o guia"
    """

    def limpar(valor):
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
            valor = valor[1:-1]
        return valor

    if not texto.startswith("---"):
        raise ValueError("o arquivo precisa começar com uma linha ---")
    fim = texto.index("\n---", 3)
    bruto = texto[3:fim]
    corpo = texto[fim + 4:].lstrip("\n")
    dados = {}
    for linha in bruto.splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue
        if ":" not in linha:
            raise ValueError("linha de frontmatter sem dois-pontos: %r" % linha)
        chave, valor = linha.split(":", 1)
        chave, valor = chave.strip(), valor.strip()
        if valor.startswith("[") and valor.endswith("]"):
            itens = [limpar(x) for x in valor[1:-1].split(",")]
            dados[chave] = [x for x in itens if x]
        else:
            dados[chave] = limpar(valor)
    return dados, corpo


# ---------------------------------------------------------------- markdown

def inline(texto):
    """Negrito, itálico, código e links. Escapa o resto."""
    marcas = []

    def guardar(html_pronto):
        marcas.append(html_pronto)
        return "\x00%d\x00" % (len(marcas) - 1)

    # código inline primeiro, para não interpretar nada lá dentro
    texto = re.sub(r"`([^`]+)`",
                   lambda m: guardar("<code>%s</code>" % e(m.group(1))), texto)
    # links
    def link(m):
        rotulo, url = m.group(1), m.group(2)
        externo = url.startswith("http") and "josivaldotech" not in url
        extra = ' rel="noopener"' if externo else ""
        if url.startswith("http"):
            extra += ' target="_blank"'
        return guardar('<a href="%s"%s>%s</a>' % (e(url), extra, inline(rotulo)))

    texto = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, texto)
    texto = e(texto)
    texto = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", texto)
    texto = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", texto)
    for i, pronto in enumerate(marcas):
        texto = texto.replace("\x00%d\x00" % i, pronto)
    return texto


def markdown(texto):
    """Subconjunto de Markdown suficiente para os posts.

    Suporta: ## e ### , parágrafos, listas numeradas, listas com -,
    citação com > (vira um aviso em destaque) e HTML solto no meio.
    """
    linhas = texto.split("\n")
    saida = []
    i = 0
    while i < len(linhas):
        linha = linhas[i]
        crua = linha.rstrip()
        if not crua.strip():
            i += 1
            continue
        # HTML solto (inclusive os comentários de "falta o passo a passo")
        if crua.lstrip().startswith("<"):
            bloco = []
            while i < len(linhas) and linhas[i].strip():
                bloco.append(linhas[i])
                i += 1
            saida.append("\n".join(bloco))
            continue
        # @video: ID | legenda  -> um segundo vídeo no meio do post
        m = re.match(r"^@video:\s*([A-Za-z0-9_-]{6,20})\s*(?:\|\s*(.*))?$", crua.strip())
        if m:
            saida.append(fachada_video(m.group(1), (m.group(2) or "").strip()
                                       or "vídeo do canal Josivaldo Tech"))
            i += 1
            continue
        m = re.match(r"^(#{2,4})\s+(.*)$", crua)
        if m:
            nivel = len(m.group(1))
            titulo = m.group(2).strip()
            saida.append('<h%d id="%s">%s</h%d>'
                         % (nivel, slugificar(titulo), inline(titulo), nivel))
            i += 1
            continue
        if re.match(r"^>\s?", crua):
            bloco = []
            while i < len(linhas) and re.match(r"^>\s?", linhas[i].rstrip()):
                bloco.append(re.sub(r"^>\s?", "", linhas[i].rstrip()))
                i += 1
            saida.append('<div class="aviso"><p>%s</p></div>'
                         % inline(" ".join(bloco).strip()))
            continue
        if re.match(r"^\d+\.\s+", crua):
            itens = []
            while i < len(linhas) and re.match(r"^\d+\.\s+", linhas[i].rstrip()):
                item = re.sub(r"^\d+\.\s+", "", linhas[i].rstrip())
                sub = []
                i += 1
                # linhas seguintes indentadas continuam o mesmo item;
                # as que começam com - viram uma lista dentro dele
                while (i < len(linhas) and linhas[i].startswith("   ")
                       and linhas[i].strip()):
                    pedaco = linhas[i].strip()
                    if pedaco.startswith(("- ", "* ")):
                        sub.append(pedaco[2:].strip())
                    elif sub:
                        sub[-1] += " " + pedaco
                    else:
                        item += " " + pedaco
                    i += 1
                html_item = inline(item)
                if sub:
                    html_item += ("\n<ul>\n%s\n</ul>"
                                  % "\n".join("<li>%s</li>" % inline(x) for x in sub))
                itens.append(html_item)
            saida.append("<ol>\n%s\n</ol>"
                         % "\n".join("<li>%s</li>" % x for x in itens))
            continue
        if re.match(r"^[-*]\s+", crua):
            itens = []
            while i < len(linhas) and re.match(r"^[-*]\s+", linhas[i].rstrip()):
                item = re.sub(r"^[-*]\s+", "", linhas[i].rstrip())
                i += 1
                # linhas seguintes indentadas continuam o mesmo item
                while (i < len(linhas) and linhas[i].startswith("  ")
                       and linhas[i].strip()
                       and not re.match(r"^\s*[-*]\s+", linhas[i])):
                    item += " " + linhas[i].strip()
                    i += 1
                itens.append(item)
            saida.append("<ul>\n%s\n</ul>"
                         % "\n".join("<li>%s</li>" % inline(x) for x in itens))
            continue
        # parágrafo
        bloco = []
        while (i < len(linhas) and linhas[i].strip()
               and not re.match(r"^(#{2,4}\s|>\s?|\d+\.\s|[-*]\s|<)", linhas[i].lstrip())):
            bloco.append(linhas[i].strip())
            i += 1
        if bloco:
            saida.append("<p>%s</p>" % inline(" ".join(bloco)))
        else:
            i += 1
    return "\n".join(saida)


# -------------------------------------------------- extrair passos e dúvidas

def extrair_passos(corpo):
    """Pega os itens da lista numerada que vem depois do título 'Passo a passo'."""
    m = re.search(r"^##\s+Passo a passo[^\n]*\n(.*?)(?=^##\s|\Z)",
                  corpo, re.S | re.M)
    if not m:
        return []
    passos = []
    linhas = m.group(1).split("\n")
    i = 0
    while i < len(linhas):
        if re.match(r"^\d+\.\s+", linhas[i]):
            texto = re.sub(r"^\d+\.\s+", "", linhas[i]).strip()
            i += 1
            while i < len(linhas) and linhas[i].startswith("   ") and linhas[i].strip():
                texto += " " + re.sub(r"^[-*]\s+", "", linhas[i].strip())
                i += 1
            passos.append(texto)
        else:
            i += 1
    return passos


def extrair_faq(corpo):
    """Pega os pares ### pergunta / resposta da seção de perguntas frequentes."""
    m = re.search(r"^##\s+Perguntas frequentes[^\n]*\n(.*?)(?=^##\s|\Z)",
                  corpo, re.S | re.M)
    if not m:
        return []
    bloco = m.group(1)
    pares = []
    partes = re.split(r"^###\s+", bloco, flags=re.M)[1:]
    for parte in partes:
        linhas = parte.split("\n")
        pergunta = linhas[0].strip()
        resposta = " ".join(x.strip() for x in linhas[1:] if x.strip())
        if pergunta and resposta:
            pares.append((pergunta, resposta))
    return pares


def so_texto(markdown_texto):
    """Tira a marcação para usar em JSON-LD."""
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", markdown_texto)
    t = t.replace("**", "").replace("*", "").replace("`", "")
    return re.sub(r"\s+", " ", t).strip()


# ----------------------------------------------------------------- template

def pagina(site, *, titulo, descricao, url_relativa, corpo, jsonld=None,
           og_imagem=None, og_tipo="article", classe_corpo=""):
    base = site["base_url"].rstrip("/")
    # Sem base_url definido o canonical sai relativo: é válido e resolve para o
    # domínio onde a página estiver servida, em vez de apontar para um endereço
    # que não é o do usuário.
    canonical = base + url_relativa
    imagem = og_imagem or (base + "/capa.svg")
    blocos_jsonld = ""
    for dado in (jsonld or []):
        blocos_jsonld += ('\n<script type="application/ld+json">%s</script>'
                          % json.dumps(dado, ensure_ascii=False, indent=1))
    return """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(titulo)s</title>
<meta name="description" content="%(descricao)s">
<link rel="canonical" href="%(canonical)s">
<meta property="og:type" content="%(og_tipo)s">
<meta property="og:site_name" content="Josivaldo Tech">
<meta property="og:locale" content="pt_BR">
<meta property="og:title" content="%(titulo)s">
<meta property="og:description" content="%(descricao)s">
<meta property="og:url" content="%(canonical)s">
<meta property="og:image" content="%(imagem)s">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="%(titulo)s">
<meta name="twitter:description" content="%(descricao)s">
<meta name="twitter:image" content="%(imagem)s">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/estilo.css">%(jsonld)s
</head>
<body%(classe)s>
<a class="pular" href="#conteudo">Pular para o conteúdo</a>
<header class="topo">
  <div class="faixa">
    <a class="marca" href="/">Josivaldo&nbsp;Tech</a>
    <nav aria-label="Seções do site">
      <ul>
%(menu)s
      </ul>
    </nav>
  </div>
</header>
<main id="conteudo">
%(corpo)s
</main>
<footer class="rodape">
  <div class="faixa">
    <p><strong>Josivaldo Tech</strong> — o passo a passo escrito dos vídeos do canal.</p>
    <p><a href="%(canal)s" target="_blank" rel="noopener">Canal no YouTube (%(handle)s)</a> · <a href="/sobre/">Sobre</a></p>
    <p class="miudo">Este site não usa cookie, não tem rastreador e não pede e-mail. O vídeo só carrega quando você clica nele.</p>
  </div>
</footer>
<script src="/video.js" defer></script>
</body>
</html>
""" % {
        "titulo": e(titulo),
        "descricao": e(descricao),
        "canonical": e(canonical),
        "imagem": e(imagem),
        "og_tipo": e(og_tipo),
        "jsonld": blocos_jsonld,
        "classe": (' class="%s"' % e(classe_corpo)) if classe_corpo else "",
        "menu": "\n".join(
            '        <li><a href="/%s/">%s</a></li>' % (e(h["slug"]), e(h["nome"]))
            for h in site["hubs"]),
        "corpo": corpo,
        "canal": e(site["canal_url"]),
        "handle": e(site["canal_handle"]),
    }


def fachada_video(video_id, titulo):
    """Thumbnail clicável: o iframe só entra depois do clique."""
    return """<figure class="video" data-video="%(id)s">
  <button class="video__abrir" type="button">
    <img src="https://i.ytimg.com/vi/%(id)s/maxresdefault.jpg"
         alt="Miniatura do vídeo: %(alt)s" width="1280" height="720" loading="lazy" decoding="async"
         onerror="this.onerror=null;this.src='https://i.ytimg.com/vi/%(id)s/hqdefault.jpg'">
    <span class="video__play" aria-hidden="true"></span>
    <span class="video__rotulo">Assistir ao vídeo: %(alt)s</span>
  </button>
  <noscript>
    <p><a href="https://www.youtube.com/watch?v=%(id)s" target="_blank" rel="noopener">Assistir ao vídeo no YouTube</a></p>
  </noscript>
  <figcaption>Clique para carregar o vídeo. Antes do clique nada é carregado do YouTube.</figcaption>
</figure>""" % {"id": e(video_id), "alt": e(titulo)}


# -------------------------------------------------------------- carregamento

def carregar_posts(site):
    pasta = os.path.join(CONTEUDO, "posts")
    posts = []
    hubs_validos = {h["slug"] for h in site["hubs"]}
    for nome in sorted(os.listdir(pasta)):
        if not nome.endswith(".md"):
            continue
        caminho = os.path.join(pasta, nome)
        with open(caminho, encoding="utf-8") as f:
            dados, corpo = ler_frontmatter(f.read())
        for obrigatorio in ("titulo", "hub", "video_id", "publicado",
                            "duracao_segundos", "descricao_meta"):
            if obrigatorio not in dados:
                raise SystemExit("%s: falta o campo '%s' no frontmatter"
                                 % (nome, obrigatorio))
        if dados["hub"] not in hubs_validos:
            raise SystemExit("%s: hub '%s' não existe em site.json"
                             % (nome, dados["hub"]))
        meta = len(dados["descricao_meta"])
        if not 120 <= meta <= 175:
            print("  aviso: %s tem meta description de %d caracteres "
                  "(o ideal é de 150 a 160)" % (nome, meta))
        post = dict(dados)
        post["arquivo"] = nome
        # titulo = o título exato do vídeo (vai para o JSON-LD do vídeo).
        # titulo_display = o que aparece no site, quando precisa ser diferente
        # (por exemplo, para tirar um emoji do h1 e da aba do navegador).
        post["titulo_display"] = dados.get("titulo_display") or dados["titulo"]
        post["slug"] = dados.get("slug") or slug_do_titulo(dados["titulo"])
        post["url"] = "/%s/%s/" % (post["hub"], post["slug"])
        post["data"] = ler_data(dados["publicado"])
        post["segundos"] = int(dados["duracao_segundos"])
        post["corpo_md"] = corpo
        post["passos"] = extrair_passos(corpo)
        post["faq"] = extrair_faq(corpo)
        post["relacionados"] = dados.get("relacionados", [])
        post["ordem"] = int(dados.get("ordem", 999))
        posts.append(post)
    por_slug = {p["slug"]: p for p in posts}
    for p in posts:
        faltando = [r for r in p["relacionados"] if r not in por_slug]
        if faltando:
            raise SystemExit("%s: relacionados apontam para post inexistente: %s"
                             % (p["arquivo"], ", ".join(faltando)))
    return posts, por_slug


def carregar_hubs(site):
    textos = {}
    pasta = os.path.join(CONTEUDO, "hubs")
    for h in site["hubs"]:
        caminho = os.path.join(pasta, h["slug"] + ".md")
        textos[h["slug"]] = ""
        if os.path.exists(caminho):
            with open(caminho, encoding="utf-8") as f:
                textos[h["slug"]] = f.read().strip()
    return textos


# ------------------------------------------------------------------ páginas

def cartao(post, site):
    return """      <li class="cartao">
        <a class="cartao__capa" href="%(url)s">
          <img src="https://i.ytimg.com/vi/%(id)s/mqdefault.jpg" alt="" width="320" height="180" loading="lazy" decoding="async">
        </a>
        <div class="cartao__texto">
          <h3><a href="%(url)s">%(titulo)s</a></h3>
          <p>%(resumo)s</p>
        </div>
      </li>""" % {
        "url": e(post["url"]),
        "id": e(post["video_id"]),
        "titulo": e(post["titulo_display"]),
        "resumo": e(post.get("resumo") or post["descricao_meta"]),
    }


def gerar_post(site, post, por_slug):
    base = site["base_url"].rstrip("/")
    hub = next(h for h in site["hubs"] if h["slug"] == post["hub"])
    corpo_md = post["corpo_md"]

    # o vídeo entra depois do primeiro parágrafo
    html_corpo = markdown(corpo_md)
    fim_p = html_corpo.find("</p>")
    video = fachada_video(post["video_id"], post["titulo"])
    if fim_p == -1:
        html_corpo = video + "\n" + html_corpo
    else:
        html_corpo = (html_corpo[:fim_p + 4] + "\n" + video
                      + html_corpo[fim_p + 4:])

    relacionados = [por_slug[s] for s in post["relacionados"]]
    bloco_relacionados = ""
    if relacionados:
        bloco_relacionados = """
  <nav class="relacionados" aria-labelledby="veja-tambem">
    <h2 id="veja-tambem">Veja também</h2>
    <ul>
%s
    </ul>
  </nav>""" % "\n".join(
            '      <li><a href="%s">%s</a></li>' % (e(r["url"]), e(r["titulo_display"]))
            for r in relacionados)

    bloco_canal = """
  <aside class="canal">
    <h2>Assista no canal</h2>
    <p>Este passo a passo é a versão escrita do vídeo
       <a href="https://www.youtube.com/watch?v=%(id)s" target="_blank" rel="noopener">%(titulo)s</a>,
       publicado em %(data)s.</p>
    <p>Se o tutorial resolveu,
       <a href="%(canal)s" target="_blank" rel="noopener">se inscreva no canal Josivaldo Tech</a> —
       é lá que sai tutorial novo toda semana.</p>
  </aside>""" % {
        "id": e(post["video_id"]),
        "titulo": e(post["titulo"]),
        "data": e(data_por_extenso(post["data"])),
        "canal": e(site["canal_url"]),
    }

    corpo = """<article class="post">
  <nav class="trilha" aria-label="Você está aqui">
    <ol>
      <li><a href="/">Início</a></li>
      <li><a href="/%(hub_slug)s/">%(hub_nome)s</a></li>
      <li aria-current="page">%(titulo_curto)s</li>
    </ol>
  </nav>
  <header class="post__topo">
    <h1>%(titulo)s</h1>
    <p class="post__meta">
      <span>Vídeo publicado em <time datetime="%(data_iso)s">%(data_ext)s</time></span>
      <span>·</span>
      <span>%(minutos)s de vídeo</span>
    </p>
  </header>
%(corpo)s
%(relacionados)s
%(canal)s
  <p class="voltar"><a href="/%(hub_slug)s/">Ver todos os tutoriais de %(hub_nome)s</a></p>
</article>""" % {
        "hub_slug": e(hub["slug"]),
        "hub_nome": e(hub["nome"]),
        "titulo": e(post["titulo_display"]),
        "titulo_curto": e(post.get("titulo_curto") or post["titulo_display"]),
        "data_iso": post["data"].isoformat(),
        "data_ext": e(data_por_extenso(post["data"])),
        "minutos": e("%d min" % max(1, round(post["segundos"] / 60))),
        "corpo": html_corpo,
        "relacionados": bloco_relacionados,
        "canal": bloco_canal,
    }

    thumb = "https://i.ytimg.com/vi/%s/maxresdefault.jpg" % post["video_id"]
    dados = [{
        "@context": "https://schema.org",
        "@type": "VideoObject",
        "name": post["titulo"],
        "description": post["descricao_meta"],
        "thumbnailUrl": [thumb],
        "uploadDate": post["data"].isoformat(),
        "duration": iso_duracao(post["segundos"]),
        "embedUrl": "https://www.youtube-nocookie.com/embed/%s" % post["video_id"],
        "contentUrl": "https://www.youtube.com/watch?v=%s" % post["video_id"],
        "inLanguage": "pt-BR",
        "publisher": {"@type": "Organization", "name": "Josivaldo Tech",
                      "url": site["canal_url"]},
    }]
    if post["passos"]:
        dados.append({
            "@context": "https://schema.org",
            "@type": "HowTo",
            "name": post["titulo"],
            "description": post["descricao_meta"],
            "inLanguage": "pt-BR",
            "totalTime": iso_duracao(post["segundos"]),
            "step": [{"@type": "HowToStep", "position": i + 1,
                      "name": so_texto(p)[:110],
                      "text": so_texto(p),
                      "url": base + post["url"] + "#passo-a-passo"}
                     for i, p in enumerate(post["passos"])],
        })
    if post["faq"]:
        dados.append({
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "inLanguage": "pt-BR",
            "mainEntity": [{"@type": "Question", "name": so_texto(q),
                            "acceptedAnswer": {"@type": "Answer",
                                               "text": so_texto(r)}}
                           for q, r in post["faq"]],
        })
    dados.append({
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Início", "item": base + "/"},
            {"@type": "ListItem", "position": 2, "name": hub["nome"],
             "item": base + "/" + hub["slug"] + "/"},
            {"@type": "ListItem", "position": 3, "name": post["titulo_display"],
             "item": base + post["url"]},
        ],
    })

    escrever(post["url"].strip("/") + "/index.html",
             pagina(site, titulo=post["titulo_display"],
                    descricao=post["descricao_meta"],
                    url_relativa=post["url"], corpo=corpo, jsonld=dados,
                    og_imagem=thumb, classe_corpo="pagina-post"))


def gerar_hub(site, hub, posts, textos_hub):
    base = site["base_url"].rstrip("/")
    # Vídeo mais novo primeiro; "ordem" só desempata vídeos do mesmo dia.
    do_hub = sorted([p for p in posts if p["hub"] == hub["slug"]],
                    key=lambda p: (p["ordem"], p["titulo"]))
    do_hub.sort(key=lambda p: p["data"], reverse=True)
    intro = textos_hub.get(hub["slug"], "")
    if do_hub:
        lista = """
  <h2 id="tutoriais">Tutoriais de %s</h2>
  <ul class="cartoes">
%s
  </ul>""" % (e(hub["nome"]), "\n".join(cartao(p, site) for p in do_hub))
    else:
        lista = """
  <div class="aviso">
    <p>Os tutoriais deste tema ainda estão sendo escritos. Enquanto isso, eles estão
       todos em vídeo no <a href="%s" target="_blank" rel="noopener">canal no YouTube</a>.</p>
  </div>""" % e(site["canal_url"])

    corpo = """<div class="hub">
  <nav class="trilha" aria-label="Você está aqui">
    <ol>
      <li><a href="/">Início</a></li>
      <li aria-current="page">%(nome)s</li>
    </ol>
  </nav>
  <header class="hub__topo">
    <h1>%(h1)s</h1>
  </header>
%(intro)s
%(lista)s
</div>""" % {
        "nome": e(hub["nome"]),
        "h1": e(hub.get("h1") or hub["titulo"]),
        "intro": markdown(intro) if intro else "",
        "lista": lista,
    }

    dados = [{
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": hub["titulo"],
        "description": hub["descricao"],
        "inLanguage": "pt-BR",
        "url": base + "/" + hub["slug"] + "/",
    }]
    if do_hub:
        dados.append({
            "@context": "https://schema.org",
            "@type": "ItemList",
            "name": "Tutoriais de " + hub["nome"],
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": p["titulo_display"],
                 "url": base + p["url"]} for i, p in enumerate(do_hub)],
        })
    dados.append({
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Início", "item": base + "/"},
            {"@type": "ListItem", "position": 2, "name": hub["nome"],
             "item": base + "/" + hub["slug"] + "/"},
        ],
    })

    og = None
    if do_hub:
        og = "https://i.ytimg.com/vi/%s/maxresdefault.jpg" % do_hub[0]["video_id"]
    escrever(hub["slug"] + "/index.html",
             pagina(site, titulo=hub["titulo"], descricao=hub["descricao"],
                    url_relativa="/" + hub["slug"] + "/", corpo=corpo,
                    jsonld=dados, og_imagem=og, og_tipo="website",
                    classe_corpo="pagina-hub"))
    return do_hub


def gerar_home(site, posts, por_hub):
    base = site["base_url"].rstrip("/")
    recentes = sorted(posts, key=lambda p: p["data"], reverse=True)[:6]

    blocos_hub = []
    for h in site["hubs"]:
        quantos = len(por_hub.get(h["slug"], []))
        if quantos:
            nota = "%d %s em texto" % (quantos,
                                       "tutorial" if quantos == 1 else "tutoriais")
        else:
            nota = "em preparo"
        blocos_hub.append("""      <li>
        <h3><a href="/%(slug)s/">%(nome)s</a></h3>
        <p>%(resumo)s</p>
        <p class="miudo">%(nota)s</p>
      </li>""" % {"slug": e(h["slug"]), "nome": e(h["nome"]),
                  "resumo": e(h["resumo"]), "nota": e(nota)})

    corpo = """<div class="home">
  <header class="capa">
    <h1>Os tutoriais do Josivaldo Tech, agora por escrito</h1>
    <p class="capa__texto">No canal <a href="%(canal)s" target="_blank" rel="noopener">Josivaldo Tech</a>
       eu gravo o passo a passo na tela do celular: Starlink, TikTok, TV, Play Store, compras online.
       Aqui está o mesmo passo a passo em texto, para você ler, conferir e seguir sem pausar o vídeo.</p>
  </header>

  <section aria-labelledby="temas">
    <h2 id="temas">Escolha o tema</h2>
    <ul class="temas">
%(hubs)s
    </ul>
  </section>

  <section aria-labelledby="recentes">
    <h2 id="recentes">Tutoriais mais recentes</h2>
    <ul class="cartoes">
%(recentes)s
    </ul>
  </section>

  <section class="canal" aria-labelledby="sobre-o-canal">
    <h2 id="sobre-o-canal">O que é o Josivaldo Tech</h2>
    <p>É um canal de tutorial de verdade: sem enrolação, sem introdução de dois minutos.
       Cada vídeo mostra a tela do aparelho e onde tocar, do começo ao fim.
       São mais de 290 vídeos e 68 mil inscritos.</p>
    <p><a href="%(canal)s" target="_blank" rel="noopener">Se inscreva no canal (%(handle)s)</a> ·
       <a href="/sobre/">Saiba mais sobre o site</a></p>
  </section>
</div>""" % {
        "canal": e(site["canal_url"]),
        "handle": e(site["canal_handle"]),
        "hubs": "\n".join(blocos_hub),
        "recentes": "\n".join(cartao(p, site) for p in recentes),
    }

    dados = [{
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": "Josivaldo Tech",
        "url": base + "/",
        "inLanguage": "pt-BR",
        "publisher": {"@type": "Organization", "name": "Josivaldo Tech",
                      "url": site["canal_url"]},
    }]
    escrever("index.html",
             pagina(site, titulo=site["titulo_home"],
                    descricao=site["descricao_home"], url_relativa="/",
                    corpo=corpo, jsonld=dados, og_tipo="website",
                    classe_corpo="pagina-home"))


def gerar_sobre(site, posts):
    corpo = """<article class="post pagina-simples">
  <nav class="trilha" aria-label="Você está aqui">
    <ol>
      <li><a href="/">Início</a></li>
      <li aria-current="page">Sobre</li>
    </ol>
  </nav>
  <h1>Sobre o Josivaldo Tech</h1>
  <p>Josivaldo Tech é um canal brasileiro de tutoriais de tecnologia do dia a dia.
     São mais de 290 vídeos e 68 mil inscritos, quase todos chegando pela busca:
     alguém com uma dúvida específica, procurando onde tocar na tela.</p>

  <h2>Por que existe este site</h2>
  <p>Vídeo é ótimo para mostrar onde fica o botão, mas ruim para conferir um passo
     no meio do caminho. Este site traz o mesmo passo a passo em texto, numerado,
     com o vídeo logo no começo de cada página. Você lê, confere, volta no passo 3
     se precisar, e só assiste se quiser ver na tela.</p>

  <h2>Como o conteúdo é escrito</h2>
  <p>Cada post aqui é escrito a partir do que o vídeo realmente mostra na tela,
     não de suposição. Se um passo mudou no aplicativo depois da gravação, o texto
     avisa. Preço, nome de menu e valor de mensalidade mudam com o tempo —
     por isso cada post diz a data em que o vídeo foi gravado.</p>

  <h2>Privacidade</h2>
  <p>Este site não usa cookie, não tem analytics, não tem pop-up e não pede e-mail.
     O vídeo do YouTube só é carregado depois que você clica na miniatura, e pelo
     endereço <code>youtube-nocookie.com</code>. Antes do clique, nada sai do seu
     navegador para o YouTube.</p>

  <h2>Links de indicação</h2>
  <p>Alguns tutoriais de compra trazem link de indicação. Quando trazem, está escrito
     na própria página. Comprar pelo link não custa nada a mais para você e, nos
     programas de indicação da Starlink, costuma render crédito para os dois lados.</p>

  <h2>Onde falar comigo</h2>
  <p>Pelos comentários dos vídeos, no canal:
     <a href="%(canal)s" target="_blank" rel="noopener">youtube.com/%(handle)s</a>.
     É lá que eu respondo dúvida de tutorial.</p>
</article>""" % {"canal": e(site["canal_url"]), "handle": e(site["canal_handle"])}

    escrever("sobre/index.html",
             pagina(site, titulo="Sobre o Josivaldo Tech e sobre este site",
                    descricao=("Quem é o Josivaldo Tech, por que o canal virou site, "
                               "como os tutoriais são escritos e por que aqui não "
                               "existe cookie nem rastreador."),
                    url_relativa="/sobre/", corpo=corpo, og_tipo="website"))


def gerar_404(site):
    corpo = """<article class="post pagina-simples">
  <h1>Esta página não existe</h1>
  <p>O endereço que você abriu não está aqui. Pode ter sido um erro de digitação
     ou um link antigo.</p>
  <p>Tente começar pelo <a href="/">início</a> ou por um dos temas:</p>
  <ul>
%s
  </ul>
</article>""" % "\n".join('    <li><a href="/%s/">%s</a></li>' % (e(h["slug"]), e(h["titulo"]))
                          for h in site["hubs"])
    escrever("404.html",
             pagina(site, titulo="Página não encontrada — Josivaldo Tech",
                    descricao="A página que você procurou não existe neste site.",
                    url_relativa="/404.html", corpo=corpo))


def gerar_sitemap(site, posts):
    base = site["base_url"].rstrip("/")
    if not base:
        # Sitemap exige endereço absoluto. Sem base_url não dá para gerar um
        # honesto, então nenhum é escrito e o robots.txt sai sem a linha Sitemap.
        escrever("robots.txt", "User-agent: *\nAllow: /\n")
        return 0
    hoje = datetime.now(timezone.utc).date().isoformat()
    urls = [(base + "/", hoje), (base + "/sobre/", hoje)]
    for h in site["hubs"]:
        urls.append((base + "/" + h["slug"] + "/", hoje))
    for p in sorted(posts, key=lambda p: p["url"]):
        urls.append((base + p["url"], p["data"].isoformat()))
    linhas = "\n".join(
        "  <url>\n    <loc>%s</loc>\n    <lastmod>%s</lastmod>\n  </url>"
        % (e(u), d) for u, d in urls)
    escrever("sitemap.xml",
             '<?xml version="1.0" encoding="UTF-8"?>\n'
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
             + linhas + "\n</urlset>\n")
    escrever("robots.txt",
             "User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % base)
    return len(urls)


def gerar_arquivos_do_pages(site):
    """Escreve os dois arquivos que o GitHub Pages precisa dentro de docs/.

    Ficam aqui, e não só no repositório, para que apagar docs/ e gerar de novo
    não derrube o domínio próprio nem reative o Jekyll.
    """
    dominio = urlparse(site["base_url"]).hostname or ""
    # o CNAME só vale para domínio próprio: no endereço do próprio GitHub, não
    if dominio and not dominio.endswith(".github.io"):
        escrever("CNAME", dominio + "\n")
    # diz ao Pages para servir os arquivos como estão, sem passar pelo Jekyll
    escrever(".nojekyll", "")


def copiar_estaticos():
    for nome in ("estilo.css", "video.js", "favicon.svg", "capa.svg"):
        origem = os.path.join(TEMAS, nome)
        if os.path.exists(origem):
            shutil.copy2(origem, os.path.join(DIST, nome))


# --------------------------------------------------------------------- main

def main():
    with open(os.path.join(CONTEUDO, "site.json"), encoding="utf-8") as f:
        site = json.load(f)

    posts, por_slug = carregar_posts(site)
    textos_hub = carregar_hubs(site)

    if os.path.isdir(DIST):
        shutil.rmtree(DIST)
    os.makedirs(DIST, exist_ok=True)

    por_hub = {}
    global PREFIXO
    PREFIXO = urlparse(site["base_url"]).path.rstrip("/")

    for h in site["hubs"]:
        por_hub[h["slug"]] = gerar_hub(site, h, posts, textos_hub)
    for p in posts:
        gerar_post(site, p, por_slug)
    gerar_home(site, posts, por_hub)
    gerar_sobre(site, posts)
    gerar_404(site)
    quantas_urls = gerar_sitemap(site, posts)
    gerar_arquivos_do_pages(site)
    copiar_estaticos()

    print("Site gerado em docs/")
    print("  %d posts" % len(posts))
    for h in site["hubs"]:
        print("    %-10s %d post(s)" % (h["slug"], len(por_hub[h["slug"]])))
    if quantas_urls:
        print("  %d endereços no sitemap.xml" % quantas_urls)
    else:
        print("  sitemap.xml NÃO gerado: defina base_url em conteudo/site.json")
        print("  (canonical saiu relativo; funciona, mas o sitemap ajuda o Google)")
    # posts com "tipo: analise" no frontmatter são análises/testes, não
    # tutoriais: não terem passo a passo é o esperado.
    sem_passos = [p["arquivo"] for p in posts
                  if not p["passos"] and p.get("tipo") != "analise"]
    if sem_passos:
        print("  ATENÇÃO, posts sem passo a passo: %s" % ", ".join(sem_passos))
    analises = [p["arquivo"] for p in posts if p.get("tipo") == "analise"]
    if analises:
        print("  %d análise(s) sem passo a passo, como esperado" % len(analises))

    if "--servir" in sys.argv:
        import http.server
        import socketserver
        os.chdir(DIST)

        class H(http.server.SimpleHTTPRequestHandler):
            extensions_map = dict(
                http.server.SimpleHTTPRequestHandler.extensions_map,
                **{".svg": "image/svg+xml"})

        with socketserver.TCPServer(("127.0.0.1", 8000), H) as s:
            print("\nServindo em http://localhost:8000 — Ctrl+C para parar")
            s.serve_forever()


if __name__ == "__main__":
    main()
