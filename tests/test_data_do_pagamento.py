"""1.17.0: o dia do pagamento é escolhido ao marcar como pago (o do atendimento ou outro). Ele decide o
mês da lista, vira a competência na janela Emitir, e a nota pode corrigir (só com o clique)."""

from datetime import date

import pytest

from omac import sistema
from omac.app import Api
from omac.atendimentos import ficha as fc
from omac.nucleo import ApiBase
from tests.fabrica import criar_nota, nome_arquivo


class Relogio:
    dia = date(2026, 12, 1)


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "cfg"))
    monkeypatch.setattr(sistema, "abrir_link", lambda u: None)
    Relogio.dia = date(2026, 12, 1)
    monkeypatch.setattr(ApiBase, "_hoje", lambda self: Relogio.dia)
    api = Api()
    pasta = tmp_path / "NFS-e 2026"
    pasta.mkdir()
    criar_nota(pasta / nome_arquivo(500, "OUTRA PESSOA", date(2026, 11, 2)), 500, date(2026, 11, 2),
               date(2026, 11, 2), "90.00", tomador="OUTRA PESSOA")
    api._cfg["pasta_notas"] = str(pasta)
    api._pasta = pasta
    return api


def _nota(api, numero, paciente, competencia, valor="200.00", emissao=date(2026, 12, 1)):
    criar_nota(api._pasta / nome_arquivo(numero, paciente.upper(), emissao, competencia), numero, competencia,
               emissao, valor, tomador=paciente.upper())
    api.notas_do_mes(competencia.year, competencia.month)  # a tela relê a pasta quando ela muda


def _salvar(api, nome, atendimento_id=None, **campos):
    r = api.atendimentos_salvar({"nome": nome, "data": "2026-11-26", "valor": "200", "forma": "pix_pj", **campos},
                                atendimento_id)
    assert "erro" not in r, r
    return r


def _de(r, nome):
    return next(a for a in r["atendimentos"] if a["nome"] == nome)


def _nomes(api, ano, mes):
    return [a["nome"] for a in api.atendimentos_listar(ano, mes)["atendimentos"]]


def test_lancado_depois_e_pago_na_data_do_atendimento_fica_no_mes_dele(api):
    """O caso do João: criado em 01/12, pago em 26/11, nota emitida com a competência 26/11."""
    r = _salvar(api, "Lia Exemplo", pago=True, pago_dia="2026-11-26")
    lia = _de(r, "Lia Exemplo")
    assert lia["pago_em"] == "2026-11-26" and lia["pago_confirmado"] and not lia["pago_sem_data"]
    assert _nomes(api, 2026, 12) == ["Lia Exemplo"]  # ainda falta a nota
    _nota(api, 501, "Lia Exemplo", date(2026, 11, 26))
    assert _nomes(api, 2026, 12) == []
    assert _nomes(api, 2026, 11) == ["Lia Exemplo"]


def test_nota_com_a_data_do_pagamento_e_achada_no_mes_do_pagamento(api):
    """Atendimento de novembro pago em 01/12: a nota sai com competência de dezembro e é dele."""
    r = _salvar(api, "Rui Exemplo", pago=True, pago_dia="2026-12-01")
    rui = _de(r, "Rui Exemplo")
    _nota(api, 502, "Rui Exemplo", date(2026, 12, 1))
    [rui] = api.atendimentos_listar(2026, 12)["atendimentos"]
    assert rui["nota_numero"] == 502 and rui["nota_situacao"] == fc.NOTA_OK
    assert rui["de_outro_mes"] == fc.PAGO_DEPOIS and rui["nota_outra_data"] == ""
    assert _nomes(api, 2026, 11) == []


def test_a_nota_prefere_o_atendimento_do_proprio_mes(api):
    _salvar(api, "Eva Exemplo", pago=True, pago_dia="2026-12-01")  # de novembro, pago em dezembro
    _salvar(api, "Eva Exemplo", data="2026-12-01", pago=True, pago_dia="2026-12-01")  # de dezembro
    _nota(api, 503, "Eva Exemplo", date(2026, 12, 1))
    por_data = {a["data"]: a for a in api.atendimentos_listar(2026, 12)["atendimentos"]}
    assert por_data["2026-12-01"]["nota_numero"] == 503 and por_data["2026-11-26"]["nota_numero"] is None


def test_dia_do_pagamento_conferido(api):
    r = api.atendimentos_salvar({"nome": "Ana", "data": "2026-11-26", "pago": True, "pago_dia": "2026-11-20"})
    assert "antes do atendimento (26/11/2026)" in r["erro"]
    r = api.atendimentos_salvar({"nome": "Ana", "data": "2026-11-26", "pago": True, "pago_dia": "2026-12-05"})
    assert "depois de hoje" in r["erro"]
    aid = _de(_salvar(api, "Ana"), "Ana")["id"]
    assert "antes do atendimento" in api.atendimentos_marcar_pago(aid, True, 2026, 12, "", "2026-11-01")["erro"]
    r = api.atendimentos_marcar_pago(aid, True, 2026, 12, "", "2026-11-26")
    # Pago, mas ainda falta a nota: continua em dezembro até ela sair.
    assert "erro" not in r and "saiu" not in r
    a = _de(r, "Ana")
    assert a["pago_em"] == "2026-11-26" and a["pago_confirmado"] and a["de_outro_mes"] == fc.PENDENTE_SEM_NOTA


def test_pagos_de_antes_ficam_sem_data_e_a_nota_pode_dar_a_data(api):
    # Pagos pela tela antiga (sem o dia): o dia em que foi marcado, "sem data".
    Relogio.dia = date(2026, 11, 28)
    _salvar(api, "Bia Antiga", pago=True)
    _salvar(api, "Caio Antigo", pago=True, data="2026-11-20")
    _nota(api, 504, "Bia Antiga", date(2026, 11, 26))
    r = api.atendimentos_listar(2026, 11)
    assert _de(r, "Bia Antiga")["pago_sem_data"] and _de(r, "Bia Antiga")["pago_em"] == "2026-11-28"
    assert r["sem_data"] == {"qtd": 2, "com_nota": 1}
    assert _de(r, "Bia Antiga")["nota_competencia"] == "2026-11-26"

    r = api.atendimentos_usar_datas_das_notas(2026, 11)
    assert r["datas_usadas"] == 1 and r["sem_data"] == {"qtd": 1, "com_nota": 0}
    bia = _de(r, "Bia Antiga")
    assert bia["pago_em"] == "2026-11-26" and bia["pago_confirmado"] and not bia["pago_sem_data"]
    # O outro escolhe na linha (a etiqueta "sem data" abre a escolha).
    caio = _de(r, "Caio Antigo")
    r = api.atendimentos_marcar_pago(caio["id"], True, 2026, 11, "", "2026-11-20")
    assert r["sem_data"]["qtd"] == 0


def test_nota_com_outro_dia_oferece_corrigir(api):
    lia = _de(_salvar(api, "Lia Exemplo", pago=True, pago_dia="2026-11-26"), "Lia Exemplo")
    _nota(api, 505, "Lia Exemplo", date(2026, 11, 28))
    [a] = api.atendimentos_listar(2026, 11)["atendimentos"]
    assert a["nota_outra_data"] == "2026-11-28" and a["pago_em"] == "2026-11-26"  # nada muda sozinho
    r = api.atendimentos_marcar_pago(lia["id"], True, 2026, 11, "", a["nota_outra_data"])
    [a] = r["atendimentos"]
    assert a["pago_em"] == "2026-11-28" and a["nota_outra_data"] == ""


def test_alterar_o_dia_do_pagamento_pela_janela(api):
    r = _salvar(api, "Davi Exemplo", pago=True, pago_dia="2026-12-01", nota="nao_precisa", vendo="2026-12")
    davi = _de(r, "Davi Exemplo")
    assert _nomes(api, 2026, 12) == ["Davi Exemplo"]
    r = _salvar(api, "Davi Exemplo", davi["id"], pago=True, pago_dia="2026-11-26", nota="nao_precisa",
                vendo="2026-12")
    assert r["saiu"] == {"nome": "Davi Exemplo", "ano": 2026, "mes": 11}
    # Salvar de novo sem mudar nada não mexe no dia.
    r = _salvar(api, "Davi Exemplo", davi["id"], pago=True, pago_dia="2026-11-26", nota="nao_precisa")
    assert _de(r, "Davi Exemplo")["pago_em"] == "2026-11-26"
    # Tirar o pago apaga o dia.
    r = api.atendimentos_marcar_pago(davi["id"], False, 2026, 11)
    assert _de(api.atendimentos_listar(2026, 12), "Davi Exemplo")["pago_confirmado"] is False
