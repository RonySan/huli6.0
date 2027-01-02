"""Consultas públicas. Não reutiliza cookies, instruções de páginas ou o token da HULI."""

import http.client
import ipaddress
import json
import re
import socket
import ssl
import time
from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser
from urllib.parse import parse_qs, quote, urlencode, urljoin, urlsplit

from .hands import HandError
from .recall import plain

MAX_BYTES = 1_500_000


def validate(url):
    """Uma URL pública por operação. Redirecionamentos passam pela mesma validação."""
    try:
        parts = urlsplit(url)
        if (
            len(url) > 2048
            or re.search(r"[\s\\\x00-\x1f\x7f]", url)
            or parts.scheme != "https"
            or not parts.hostname
            or parts.username is not None
            or parts.port not in (None, 443)
            or parts.fragment
        ):
            raise ValueError
        host = parts.hostname.encode("idna").decode()
        if not re.fullmatch(r"[a-zA-Z0-9.-]+", host):
            raise ValueError
        return host, quote(parts.path or "/", safe="/%:@-._~!$&'()*+,;=") + (
            "?" + quote(parts.query, safe="=&%+/:?;,@-._~") if parts.query else ""
        )
    except (UnicodeError, ValueError):
        raise HandError(
            "Use um endereço HTTPS público sem senha, fragmento ou porta especial."
        ) from None


def public_ip(host):
    addresses = [
        ipaddress.ip_address(info[4][0])
        for info in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    ]
    if not addresses or any(
        not ip.is_global or ip.is_multicast or ip.is_reserved or getattr(ip, "ipv4_mapped", None)
        for ip in addresses
    ):
        raise HandError("Só consulto sites públicos.")
    return str(next((ip for ip in addresses if ip.version == 4), addresses[0]))


@dataclass
class Page:
    url: str
    status: int
    body: str


def _request(url, data, headers, deadline):
    host, path = validate(url)
    # Conecta ao IP já validado, mas verifica o certificado TLS pelo nome original.
    ip = public_ip(host)
    timeout = max(0.2, min(7, deadline - time.monotonic()))
    conn = http.client.HTTPSConnection(host, timeout=timeout)
    try:
        with socket.create_connection((ip, 443), timeout=timeout) as raw:
            conn.sock = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
            conn.request(
                "POST" if data is not None else "GET",
                path,
                data,
                {"User-Agent": "HULI/6.4.1", "Accept-Encoding": "identity", **headers},
            )
            with conn.getresponse() as response:
                if 300 <= response.status < 400:
                    return Page(url, response.status, response.getheader("Location", ""))
                if data is not None:
                    return Page(url, response.status, "")
                if response.headers.get_content_type() not in {
                    "text/html",
                    "text/plain",
                    "application/json",
                    "application/xhtml+xml",
                }:
                    return Page(url, response.status, "")
                buf = bytearray()
                while chunk := response.read1(65536):
                    buf.extend(chunk)
                    if len(buf) > MAX_BYTES or time.monotonic() > deadline:
                        raise HandError("A página ultrapassou o limite de tamanho ou tempo.")
                charset = response.headers.get_content_charset() or "utf-8"
                return Page(url, response.status, buf.decode(charset, errors="replace"))
    finally:
        conn.close()


def fetch(url, data=None, headers=None):
    deadline = time.monotonic() + 14
    try:
        for _ in range(4):
            page = _request(url, data, headers or {}, deadline)
            if page.status not in (301, 302, 303, 307, 308):
                return page
            if data is not None or headers or not page.body:
                raise HandError("Redirecionamento bloqueado. Confira o destino antes de repetir.")
            url = urljoin(url, page.body)
    except (OSError, http.client.HTTPException, LookupError, ValueError):
        raise HandError(
            "Sem resposta verificável do site. Confira o endereço e a conexão."
        ) from None
    raise HandError("Redirecionamentos demais.")


def successful(page):
    if not 200 <= page.status < 300:
        raise HandError(f"O site respondeu com HTTP {page.status}.")
    return page.body


class Visible(HTMLParser):
    """Extrai texto e links de resultados sem executar scripts."""

    def __init__(self):
        super().__init__()
        self.hidden = 0
        self.parts = []
        self.results = []
        self.link = None
        self.snippet = None
        self.excerpts = {}

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "template"}:
            self.hidden += 1
        fields = dict(attrs)
        classes = (fields.get("class") or "").split()
        if {"result__snippet", "result-snippet"}.intersection(classes) and self.results:
            self.snippet = (tag, len(self.parts))
        if tag == "a" and {"result__a", "result-link"}.intersection(classes):
            self.link = (fields.get("href") or "", len(self.parts))

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "template"}:
            self.hidden = max(0, self.hidden - 1)
        if self.snippet and tag == self.snippet[0]:
            self.excerpts[self.results[-1][1]] = " ".join(self.parts[self.snippet[1] :])
            self.snippet = None
        if tag == "a" and self.link:
            url, start = self.link
            self.link = None
            parsed = urlsplit(url)
            if parsed.path.startswith("/l/"):
                url = parse_qs(parsed.query).get("uddg", [""])[0]
            if url.startswith("https://"):
                self.results.append((" ".join(self.parts[start:]), url))

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def readable(body):
    page = Visible()
    page.feed(body)
    text = " ".join(" ".join(page.parts).split())
    if not text or re.search(
        r"(enable javascript|just a moment\.\.\.|checking your browser|aes\.js|toNumbers\()",
        body,
        re.I,
    ):
        raise HandError(
            "Verificação inconclusiva. A página pode exigir um navegador com JavaScript."
        )
    return text


def inspect(url):
    page = fetch(url)
    if not 200 <= page.status < 300:
        return f"HTTP {page.status}", ""
    try:
        text = readable(page.body)
    except HandError:
        return f"HTTP {page.status} · conteúdo não verificável", ""
    return f"HTTP {page.status} · página respondeu", text


def inspect_health(url):
    """Modo opcional para uma rota pública do aplicativo que devolve JSON."""
    page = fetch(url)
    if not 200 <= page.status < 300:
        return f"HTTP {page.status}", ""
    try:
        payload = json.loads(page.body)
    except (ValueError, RecursionError):
        payload = None
    if not isinstance(payload, dict) or not ("ok" in payload or "status" in payload):
        return f"HTTP {page.status} · saúde não verificável", ""
    ok = payload.get("ok", True) is True and payload.get("status", "ok") == "ok"
    if not ok:
        return f"HTTP {page.status} · aplicação informou falha", ""
    # Campos variáveis do serviço não devem disparar avisos de alteração.
    return f"HTTP {page.status} · saúde confirmada", "ok"


def read(url):
    page = fetch(url)
    return f"{page.url}\n{readable(successful(page))[:5000]}"


def _cash_price(text):
    """Descarta parcelas e só compara preços com uma interpretação única."""
    values = {}
    cash = {}
    for price in re.finditer(r"R\$\s*(\d{1,3}(?:\.\d{3})+|\d+),(\d{2})\b", text):
        before = text[max(0, price.start() - 48) : price.start()].lower()
        after = text[price.end() : price.end() + 36].lower()
        if re.search(r"(?:\d+\s*x|parcelas?|frete)(?:\s+de)?[: ]*$", before):
            continue
        if re.match(r"\s*(?:por parcela|/m[eê]s|mensais|cada parcela)\b", after):
            continue
        amount = int(price[1].replace(".", "")) * 100 + int(price[2])
        values[amount] = price[0]
        if re.search(r"(?:[àa] vista|pix)[: ]*$", before) or re.match(
            r"\s*(?:[àa] vista|no pix)\b", after
        ):
            cash[amount] = price[0]
    choices = cash or values
    return next(iter(choices.items())) if len(choices) == 1 else None


def compare(first, second):
    lines = []
    prices = []
    for url in (first, second):
        page = fetch(url)
        body = readable(successful(page))
        price = _cash_price(body)
        lines.append(f"{page.url}\n{body[:350]}")
        if price:
            prices.append(price[0])
            lines.append("Preço identificado · " + price[1])
    if len(prices) == 2:
        diff = abs(prices[0] - prices[1])
        cheaper = "Iguais" if not diff else f"Menor valor na página {prices.index(min(prices)) + 1}"
        lines.append(
            f"{cheaper}. Diferença de R$ {diff // 100},{diff % 100:02}. Confira parcelas e frete."
        )
    else:
        lines.append(
            "Preciso de um preço único por página. Confira se há parcelas ou mais de uma oferta."
        )
    return "\n".join(lines)


def matching(query, title):
    """Exija cada termo relevante inteiro no título, sem aproximação ortográfica."""
    ignore = {
        "o",
        "que",
        "e",
        "a",
        "os",
        "as",
        "de",
        "da",
        "do",
        "das",
        "dos",
        "um",
        "uma",
        "em",
        "no",
        "na",
        "para",
        "sobre",
        "preco",
        "precos",
        "reais",
        "hoje",
        "agora",
        "quanto",
        "custa",
    }

    def words(value):
        return set(re.findall(r"\w+(?:\+\+|#)?", plain(value)))

    wanted = words(query) - ignore
    return bool(wanted and wanted <= words(title))


def _public_search(query):
    """A busca de verbetes é uma alternativa identificada, sem chave de API."""
    url = "https://html.duckduckgo.com/html/?" + urlencode({"q": query, "kl": "br-pt"})
    parser = Visible()
    try:
        parser.feed(successful(fetch(url)))
    except (HandError, ValueError):
        pass
    if any(matching(query, title) for title, _ in parser.results):
        return parser.results, parser.excerpts, ""
    # Um verbete não confirma preço, notícia recente nem disponibilidade.
    if re.search(
        r"\b(?:pre[cç]os?|ofertas?|not[ií]cias?|hoje|agora|cota[cç][aã]o|quanto custa)\b",
        query,
        re.I,
    ):
        return [], {}, ""
    params = urlencode({"action": "query", "list": "search", "srsearch": query, "format": "json"})
    results = []
    snippets = {}
    try:
        response = json.loads(successful(fetch("https://pt.wikipedia.org/w/api.php?" + params)))
        for entry in response["query"]["search"][:5]:
            destination = "https://pt.wikipedia.org/wiki/" + quote(
                entry["title"].replace(" ", "_"), safe=""
            )
            results.append((entry["title"], destination))
            snippets[destination] = unescape(re.sub(r"<[^>]+>", "", entry.get("snippet", "")))
    except (HandError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        return [], {}, ""
    return results, snippets, "Busca geral indisponível. Verbetes da Wikipédia em português\n\n"


def search(query, key=""):
    if len(query) > 350:
        raise HandError("Reduza a busca para até 350 caracteres.")
    intro = ""
    if key:
        url = "https://api.search.brave.com/res/v1/web/search?" + urlencode(
            {"q": query, "country": "br", "count": 5}
        )
        data = json.loads(successful(fetch(url, headers={"X-Subscription-Token": key})))
        rows = data.get("web", {}).get("results", [])
        results = [(r["title"], r["url"]) for r in rows]
        snippets = {r["url"]: re.sub(r"<[^>]+>", "", r.get("description", "")) for r in rows}
    else:
        results, snippets, intro = _public_search(query)
    items = {}
    for title, url in results:
        if not isinstance(title, str) or not isinstance(url, str):
            continue
        title = " ".join(unescape(re.sub(r"<[^>]+>", "", title)).split())
        if not matching(query, title[:180]):
            continue
        try:
            host, _ = validate(url)
            if host == "localhost" or host.endswith((".local", ".localhost")):
                continue
            if re.fullmatch(r"[0-9.]+", host) and not ipaddress.ip_address(host).is_global:
                continue
        except (HandError, ValueError):
            continue
        if url not in items:
            excerpt = " ".join(snippets.get(url, "").split())[:300]
            items[url] = f"Fonte · {title[:180]}\n{excerpt}\n{url}"
        if len(items) == 5:
            break
    if not items:
        return (
            "Não encontrei resultado confiável. Envie o endereço HTTPS de uma página específica para eu ler."
            "\nAbrir a pesquisa no navegador\nhttps://www.google.com/search?"
            + urlencode({"q": query})
        )
    if len(items) > 1:
        intro += "Encontrei estas opções. Qual fonte deseja consultar?\n\n"
    return intro + "\n\n".join(items.values())


def weather(city):
    url = "https://geocoding-api.open-meteo.com/v1/search?" + urlencode(
        {"name": city, "count": 1, "language": "pt"}
    )
    cities = json.loads(successful(fetch(url))).get("results", [])
    if not cities:
        return "Cidade não encontrada. Use ‘tempo em São Paulo’."
    local = cities[0]
    url = "https://api.open-meteo.com/v1/forecast?" + urlencode(
        {
            "latitude": local["latitude"],
            "longitude": local["longitude"],
            "timezone": "auto",
            "current": "temperature_2m,apparent_temperature",
            "forecast_days": 1,
            "daily": "precipitation_probability_max,temperature_2m_min,temperature_2m_max",
        }
    )
    forecast = json.loads(successful(fetch(url)))
    now, day = forecast["current"], forecast["daily"]
    return (
        f"{local['name']} ({local['country_code']}), {now['time'].replace('T', ' ')}. "
        f"{now['temperature_2m']} °C, sensação de {now['apparent_temperature']} °C. "
        f"Hoje de {day['temperature_2m_min'][0]} a {day['temperature_2m_max'][0]} °C. "
        f"Chance máxima de chuva {day['precipitation_probability_max'][0]}%. Fonte: Open-Meteo."
    )


def post_form(url, fields):
    page = fetch(
        url,
        data=urlencode(fields).encode("ascii"),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    successful(page)
    return f"Formulário enviado. Resposta HTTP {page.status} de {url}."
