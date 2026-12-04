"""1.18.1: o dia até o qual o Relatório mensal (notas e extrato) abre no mês anterior."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from omac import config

UI = Path(__file__).resolve().parent.parent / "omac" / "ui"
NODE = shutil.which("node")

PROGRAMA = r"""
const fs = require("fs");
const nucleo = fs.readFileSync(process.argv.at(-1), "utf8");
eval(nucleo.match(/function mesDoRelatorio[\s\S]*?\n}\r?\n/)[0] + "; globalThis.mesDoRelatorio = mesDoRelatorio;");
const casos = JSON.parse(fs.readFileSync(0, "utf8"));
console.log(JSON.stringify(casos.map(([a, m, d, ate]) => mesDoRelatorio(new Date(a, m - 1, d), ate))));
"""


def test_padrao_e_limites_da_configuracao():
    assert config.normalizar({})["relatorio_mes_anterior_ate"] == 15  # como era antes da opção
    assert config.normalizar({"relatorio_mes_anterior_ate": 0})["relatorio_mes_anterior_ate"] == 0
    assert config.normalizar({"relatorio_mes_anterior_ate": 40})["relatorio_mes_anterior_ate"] == 28
    assert config.normalizar({"relatorio_mes_anterior_ate": "x"})["relatorio_mes_anterior_ate"] == 15


@pytest.mark.skipif(not NODE, reason="sem Node na máquina")
def test_mes_em_que_o_relatorio_abre():
    casos = [
        (2026, 12, 4, 15),   # começo do mês, padrão: novembro
        (2026, 12, 15, 15),  # o próprio dia ainda conta
        (2026, 12, 16, 15),  # depois: dezembro
        (2026, 12, 4, 0),    # desligado: sempre o atual
        (2026, 12, 4, 3),    # até o dia 3: no dia 4 já é dezembro
        (2027, 1, 10, 15),   # janeiro volta para dezembro do ano anterior
    ]
    saida = subprocess.run([NODE, "-e", PROGRAMA, str(UI / "nucleo.js")], input=json.dumps(casos),
                           capture_output=True, text=True, check=True).stdout
    assert json.loads(saida) == [[2026, 11], [2026, 11], [2026, 12], [2026, 12], [2026, 12], [2026, 12]]
