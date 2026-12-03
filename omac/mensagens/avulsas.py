"""As mensagens que saem pela aba Lembretes → Mensagens (1.18.0), sem um atendimento ou uma nota.

Só os tópicos que dá para montar com a pessoa (e o tratamento dela, se tiver): pedir avaliação,
agendar, confirmar o dia, agendar retorno e a mensagem livre. O texto pode ser mudado só para
este envio: chega aqui como `modelos` ({versão: texto}); o que não vier usa o das Configurações.
"""

from __future__ import annotations

from datetime import date

from ..whatsapp import catalogo as cat
from ..whatsapp import variaveis as vr
from .historico import LIVRE, TITULOS_EXTRAS, RegistroInvalido

TOPICOS = [cat.AVALIACAO, cat.AGENDAR, cat.CONFIRMAR, cat.RETORNO, LIVRE]
PADROES_DA_LIVRE = {cat.PACIENTE: "[assinatura]Olá, [primeiro-nome-do-paciente].\n",
                    cat.RESPONSAVEL: "[assinatura]Olá, [primeiro-nome-do-responsavel].\n"}


def _variaveis(tipo: str) -> dict[str, str]:
    return vr.VARIAVEIS_DA_PESSOA if tipo == LIVRE else cat.tipo(tipo).variaveis


def _padrao(cfg: dict, tipo: str, versao: str) -> str:
    return PADROES_DA_LIVRE[versao] if tipo == LIVRE else cat.modelo(cfg, tipo, versao)


def certo(tipo: str) -> str:
    if tipo not in TOPICOS:
        raise RegistroInvalido("Escolha a mensagem.")
    return tipo


def topicos(cfg: dict) -> list[dict]:
    lista = []
    for tipo in TOPICOS:
        t = cat.POR_CHAVE.get(tipo)
        lista.append({
            "tipo": tipo,
            "titulo": t.titulo if t else TITULOS_EXTRAS[tipo],
            "variaveis": [{"nome": k, "descricao": v} for k, v in _variaveis(tipo).items()],
            "versoes": [{"versao": v, "rotulo": cat.ROTULOS_PACIENTE[v], "modelo": _padrao(cfg, tipo, v)}
                        for v in (cat.PACIENTE, cat.RESPONSAVEL)],
            "precisa_consulta": tipo == cat.CONFIRMAR,
        })
    return lista


def modelo(cfg: dict, tipo: str, modelos: dict | None, versao: str) -> str:
    texto = str((modelos or {}).get(versao) or "").replace("\r\n", "\n").strip()
    return texto or _padrao(cfg, tipo, versao)


def desconhecidas(tipo: str, modelos: dict | None) -> list[str]:
    vistas: list[str] = []
    for texto in (modelos or {}).values():
        vistas += [v for v in vr.desconhecidas(texto, _variaveis(tipo)) if v not in vistas]
    return vistas


def montar(cfg: dict, tipo: str, modelos: dict | None, destinatario: str, papel: str, paciente: str,
           hoje: date, consulta: str = "") -> str:
    texto = modelo(cfg, certo(tipo), modelos, cat.versao_para(papel))
    v = vr.valores_tratamento(cfg.get("assistente_nome", ""), destinatario, paciente, hoje, consulta)
    return vr.limpar(vr.preencher(texto, v))
