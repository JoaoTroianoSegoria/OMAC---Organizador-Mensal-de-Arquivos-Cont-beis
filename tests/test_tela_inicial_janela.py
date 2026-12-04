"""1.19.0: qualquer tela do menu ao abrir o OMAC e a janela no meio da área útil da tela."""

import re
from pathlib import Path

import pytest

from omac import config
from omac.janela import posicao

UI = Path(__file__).resolve().parent.parent / "omac" / "ui"


def test_todas_as_telas_do_menu_podem_abrir_primeiro():
    html = (UI / "index.html").read_text(encoding="utf-8")
    menu = set(re.findall(r'class="menu-item" data-view="([a-z]+)"', html)) - {"config", "relatorio"}
    opcoes = set(re.findall(r'<option value="([a-z]+)"', html.split('id="cfg-abrir-em"')[1].split("</select>")[0]))
    assert opcoes == menu | {"notas", "extrato"}  # o Relatório entra pelas duas abas
    assert opcoes == config._VALIDOS["abrir_em"]


@pytest.mark.parametrize("valor", ["notas", "extrato", "atendimentos", "textos"])
def test_tela_escolhida_fica_guardada(valor):
    assert config.normalizar({"abrir_em": valor})["abrir_em"] == valor


@pytest.mark.parametrize("area, tamanho, esperado", [
    # 1920×1080 com a barra de tarefas embaixo (48 px), escala 100%: cabe inteira, no meio.
    ((0, 0, 1920, 1032), (1200, 780), (360, 126, 1200, 780)),
    # Mesma tela em 125%: 1500×975 não passa de 95% da altura (980), fica no meio.
    ((0, 0, 1920, 1032), (1500, 975), (210, 28, 1500, 975)),
    # Em 150%: 1800×1170 não cabe na altura; encolhe para 95% dela e fica no meio.
    ((0, 0, 1920, 1032), (1800, 1170), (60, 26, 1800, 980)),
    # 1600×900 com a barra embaixo (40 px).
    ((0, 0, 1600, 860), (1200, 780), (200, 40, 1200, 780)),
    # Segundo monitor à direita, barra de tarefas à esquerda dele.
    ((1980, 0, 3840, 1080), (1200, 780), (2310, 150, 1200, 780)),
])
def test_janela_no_meio_da_area_util(area, tamanho, esperado):
    assert posicao(area, tamanho) == esperado


def test_tela_menor_que_o_minimo_encosta_no_topo():
    x, y, larg, alt = posicao((0, 0, 1024, 600), (1200, 780), minimo=(760, 600))
    assert (larg, alt) == (972, 600) and y == 0
