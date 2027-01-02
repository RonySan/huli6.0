"""Pedidos operacionais sem ferramenta compatível nunca recebem um recibo do modelo."""

import re

from .recall import plain

TARGET = re.compile(
    r"\b(?:tarefas?|prazos?|lembretes?|avisos?|itens|item|compras?|notas?|anotacoes|"
    r"lancamentos?|despesas?|receitas?|orcamento|saldo|memorias?|preferencias?|"
    r"compromissos?|agenda|recorrencia|programas?|aplicativos?|arquivos?|pastas?|"
    r"whatsapp|e-?mail|monitor|alertas?)\b"
)
ORDER = re.compile(
    r"\b(?:apag|exclu|remov|cancel|estorn|registr|inclu|tir|marc|marqu|alter|modifiqu|"
    r"finaliz|conclu|adi|prioriz|reabr|atualiz|agende|agendar|desmarqu|desativ|ativ|dispens|"
    r"fix|desfix|adicion|mud|guard|grav|memorize|salv|execut|envie|enviar|pague|pagar|"
    r"abr|fech|edite|editar|renome|mov|compr|cri|reagend|defin|limp|resolv|delet)"
    r"(?:a|e|i|o|ar|er|ir|am|em|ando|indo)?\b"
)
# Também evita exibir confirmações espontâneas mesmo fora dos padrões de comando.
CLAIM = re.compile(
    r"\b(?:apaguei|exclui|removi|cancelei|estornei|registrei|marquei|agendei|adicionei|"
    r"guardei|gravei|memorizei|salvei|enviei|paguei|comprei|priorizei|criei|abri|"
    r"conclui|atualizei|defini|editei|executei|movi|alterei|anotei|finalizei|fixei|"
    r"reagendei|adiei|corrigi|dei baixa|ja fiz|ja esta feito|tudo certo com (?:a|o) (?:tarefa|lembrete|item)|"
    r"(?:(?:vou|irei) (?:ja )?(?:marcar|alterar|agendar|apagar|excluir|salvar|guardar|cancelar|enviar|atualizar|registrar|anotar)|"
    r"(?:marcar|agendar|cancelar|salvar|guardar|enviar|apagar|registrar|alterar|atualizar|anotar)ei))\b"
)
RECEIPT = re.compile(
    r"^(?:ok\W+|sim\W+)?(?:pronto|feito|confirmado|resolvido|concluido|tudo feito)(?:[.!]+|$)"
)
DONE = re.compile(
    r"\b(?:feit|concluid|efetuad|alterad|removid|excluid|cancelad|comprad|salv|"
    r"marcad|atualizad|agendad|apagad|registrad|definid|estornad|enviad|criad|executad)[oa]s?\b"
)


def guidance(text):
    key = plain(text)
    if "lembrete" in key:
        example = "cancele o lembrete 24"
    elif "compra" in key or "item" in key:
        example = "marque o item 26 como comprado"
    elif "arquivo" in key or "pasta" in key:
        example = "crie o arquivo teste.txt com Olá"
    elif "memoria" in key or "guard" in key:
        example = "guarde que o portão é azul"
    elif "nota" in key:
        example = "anote: verificar o portão"
    elif "despesa" in key or "lancamento" in key:
        example = "estornar lançamento 1"
    elif "programa" in key or "abr" in key:
        example = "abra a Calculadora"
    else:
        example = "a tarefa 1 vence sexta"
    return f"Não executei nada. Peça uma ação de cada vez, por exemplo “{example}”. Digite ajuda para consultar os comandos."


def requested(text):
    key = plain(text)
    if re.match(
        r"^(?:como (?:faco|posso|criar|cancelar|alterar|apagar)|explique|traduza|"
        r"redija|reescreva|escreva (?:uma? )?(?:mensagem|texto|carta|email|e-mail)|"
        r"sugira|o que significa)\b",
        key,
    ):
        return False
    if TARGET.search(key) and (
        ORDER.search(key)
        or re.search(
            r"\b(?:vence|prazo|d(?:e|a|ar) (?:baixa|como)|bota|coloque|jogue fora|lembre|desfaca|troque|risque|acerte|termine|ponha|arquive)\b",
            key,
        )
    ):
        return True
    return bool(
        re.match(
            r"^(?:(?:voce |vc )?(?:pode|poderia|consegue) |quero que (?:voce )?)?"
            r"(?:cancela|cancele|cancelar|exclua|excluir|apague|apaga|apagar|remova|remover|estorne|marque|marcar|conclua|"
            r"(?:de|da|dar) baixa|(?:mude|muda|altere|resolva|resolve|desfaca|tire|tira|limpe|faca|faz) (?:isso|aquilo|essa|esse|aquela|aquele)|"
            r"vence|reagende|agende|lembre|adicione|envie|pague|abra|rode|execute|"
            r"salve|guarde|grave|fixe|delete|registre|desmarque|dispense|compre)\b",
            key,
        )
    )


def claim(text):
    key = plain(text)
    return bool(
        RECEIPT.match(key.strip()) or CLAIM.search(key) or (TARGET.search(key) and DONE.search(key))
    )


class SafeStream:
    """Segura o início de possíveis recibos mesmo se a palavra vier em vários tokens."""

    def __init__(self, send):
        self.send = send
        self.text = ""
        self.pending = ""
        self.blocked = False

    def __call__(self, part):
        if self.blocked:
            return
        self.text += part
        self.pending += part
        if re.fullmatch(
            r"(?:pronto|feito|confirmado|resolvido|concluido|tudo feito)\s*", plain(self.text)
        ):
            return
        if claim(self.text):
            self.blocked = True
            return
        if re.search(
            r"\b(?:pronto|feito|ok|certo|ja|vou|irei|foi|confirmado|sim)\W*$", plain(self.text)
        ):
            return
        self.flush()

    def flush(self):
        if self.pending and not self.blocked:
            self.send(self.pending)
            self.pending = ""
