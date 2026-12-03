"""O histórico das mensagens enviadas pelo WhatsApp (1.18.0).

O OMAC nunca envia sozinho: abre a conversa e a pessoa aperta enviar. Por isso a mensagem só entra
aqui quando a pessoa confirma ("Enviei"), em qualquer tela (Atendimentos, Tratamentos, Notas,
Lembretes e a aba Mensagens). Guarda quem recebeu, de quem era o assunto, o tipo e o texto que foi.
Os nomes não ficam aqui (só os ids, como em todo arquivo do OMAC): vêm dos contatos ao mostrar.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime

from ..texto import normalizar
from ..whatsapp import catalogo as cat

LIVRE = "livre"
TITULOS_EXTRAS = {LIVRE: "Mensagem livre"}
APAGADO = "(contato apagado)"
ULTIMAS_NA_FICHA = 8


class RegistroInvalido(ValueError):
    """Tipo desconhecido, sem destinatário ou sem texto."""


def titulo(tipo: str) -> str:
    if tipo in cat.POR_CHAVE:
        return cat.POR_CHAVE[tipo].titulo
    return TITULOS_EXTRAS.get(tipo, tipo)


def tipos_validos() -> list[str]:
    return [t.chave for t in cat.TIPOS] + list(TITULOS_EXTRAS)


def registrar(enviadas: list[dict], dados: dict, agora: datetime) -> dict:
    tipo = str(dados.get("tipo") or "")
    if tipo not in tipos_validos():
        raise RegistroInvalido("Mensagem desconhecida.")
    contato_id = str(dados.get("contato_id") or "")
    if not contato_id:
        raise RegistroInvalido("Não sei para quem foi a mensagem.")
    texto = str(dados.get("texto") or "").replace("\r\n", "\n").strip()
    item = {
        "id": uuid.uuid4().hex,
        "data": agora.date().isoformat(),
        "hora": agora.strftime("%H:%M"),
        "tipo": tipo,
        "contato_id": contato_id,
        "paciente_id": str(dados.get("paciente_id") or ""),
        "papel": " ".join(str(dados.get("papel") or "").split()),
        "texto": texto,
    }
    enviadas.append(item)
    return item


def remover(enviadas: list[dict], registro_id: str) -> None:
    enviadas[:] = [x for x in enviadas if x["id"] != registro_id]


def _ordem(item: dict) -> tuple:
    return item["data"], item.get("hora", "")


def da_pessoa(item: dict, contato_id: str) -> bool:
    """A mensagem foi para a pessoa ou era sobre ela (paciente de quem o responsável recebeu)."""
    return contato_id in (item["contato_id"], item["paciente_id"])


def filtrar(enviadas: list[dict], de: str = "", ate: str = "", pessoa: str = "", tipo: str = "") -> list[dict]:
    """Do mais recente para o mais antigo. `de`/`ate` em AAAA-MM-DD (pontas incluídas)."""
    lista = [x for x in enviadas
             if (not de or x["data"] >= de) and (not ate or x["data"] <= ate)
             and (not pessoa or da_pessoa(x, pessoa)) and (not tipo or x["tipo"] == tipo)]
    # No mesmo minuto, a guardada por último vem primeiro (sorted mantém a ordem dos empates).
    return sorted(reversed(lista), key=_ordem, reverse=True)


def ultimas_por_paciente(enviadas: list[dict], tipo: str) -> dict[str, str]:
    """{paciente_id: data da última mensagem desse tipo} (para o "avaliação pedida em")."""
    ultimas: dict[str, str] = {}
    for x in enviadas:
        quem = x["paciente_id"] or x["contato_id"]
        if x["tipo"] == tipo and x["data"] > ultimas.get(quem, ""):
            ultimas[quem] = x["data"]
    return ultimas


def vista(item: dict, nomes: dict[str, str]) -> dict:
    """Pronto para a tela: o nome de quem recebeu e, se foi um responsável, de quem era o assunto."""
    para = nomes.get(item["contato_id"], APAGADO)
    sobre = item["paciente_id"] if item["paciente_id"] != item["contato_id"] else ""
    return {**item, "titulo": titulo(item["tipo"]), "para": para,
            "de": nomes.get(sobre, APAGADO) if sobre else ""}


def pessoas(enviadas: list[dict], nomes: dict[str, str]) -> list[dict]:
    """Quem aparece no histórico (para o filtro): [{"id", "nome"}], em ordem de nome."""
    ids = {x["contato_id"] for x in enviadas} | {x["paciente_id"] for x in enviadas if x["paciente_id"]}
    return sorted(({"id": i, "nome": nomes[i]} for i in ids if i in nomes), key=lambda p: normalizar(p["nome"]))


def tipos_usados(enviadas: list[dict]) -> list[dict]:
    usados = {x["tipo"] for x in enviadas}
    return [{"tipo": t, "titulo": titulo(t)} for t in tipos_validos() if t in usados]


def data_valida(texto: str) -> str:
    """"" ou uma data AAAA-MM-DD; qualquer outra coisa vira ""."""
    try:
        return date.fromisoformat(str(texto or "")).isoformat()
    except ValueError:
        return ""
