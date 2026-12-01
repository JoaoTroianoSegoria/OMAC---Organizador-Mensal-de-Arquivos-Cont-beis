"""1.16.0: a pesquisa das listas (ui/pesquisa.js), rodada no Node quando ele existe na máquina."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

UI = Path(__file__).resolve().parent.parent / "omac" / "ui"
NODE = shutil.which("node")

# O normalizarNome do nucleo.js + a pesquisa.js, e uma função que diz quem casa com cada pesquisa.
PROGRAMA = r"""
const fs = require("fs");
const [arqNucleo, arqPesquisa] = process.argv.slice(-2);
const nucleo = fs.readFileSync(arqNucleo, "utf8");
const normalizar = nucleo.match(/function normalizarNome[\s\S]*?\n}\r?\n/)[0];
eval(normalizar + fs.readFileSync(arqPesquisa, "utf8").replace('"use strict";', "") +
  "; globalThis.termosDaPesquisa = termosDaPesquisa; globalThis.casa = casa;" +
  " globalThis.textosDoItem = textosDoItem; globalThis.textoDosCampos = textoDosCampos;");
const { campos, itens, pesquisas } = JSON.parse(fs.readFileSync(0, "utf8"));
const cs = campos.map(([rotulo, chave, tipo]) => ({ rotulo, tipo, valor: (x) => x[chave] }));
const saida = { placeholder: textoDosCampos(cs), achados: {} };
for (const q of pesquisas) {
  saida.achados[q] = Object.keys(itens).filter((k) => casa(termosDaPesquisa(q), textosDoItem(cs, itens[k])));
}
console.log(JSON.stringify(saida));
"""

CAMPOS = [["nome", "nome"], ["data", "data"], ["pagamento", "forma"], ["valor", "valor", "dinheiro"]]
ITENS = {
    "mil": {"nome": "Maria José", "data": "10/11/2026", "forma": "Crédito 3x", "valor": 100000},
    "cem": {"nome": "Bia", "data": "05/12/2026", "forma": "Pix PJ", "valor": 10000},
    "dez_mil": {"nome": "Caio", "data": "01/12/2026", "forma": "Dinheiro", "valor": 1000000},
    "quebrado": {"nome": "Davi", "data": "02/12/2026", "forma": "Débito", "valor": 15050},
    "sem_valor": {"nome": "Eva", "data": "03/12/2026", "forma": "", "valor": None},
}


@pytest.fixture(scope="module")
def achados():
    if not NODE:
        pytest.skip("Node não está instalado nesta máquina")

    def rodar(pesquisas):
        entrada = json.dumps({"campos": CAMPOS, "itens": ITENS, "pesquisas": pesquisas})
        r = subprocess.run([NODE, "-e", PROGRAMA, "--", str(UI / "nucleo.js"), str(UI / "pesquisa.js")],
                           input=entrada, capture_output=True, text=True, encoding="utf-8", check=True)
        return json.loads(r.stdout)

    return rodar


@pytest.mark.parametrize("digitado", ["1000", "1.000", "1,000", "R$ 1000", "R$1.000", "r$ 1.000,00",
                                      "1000,00", "1.000,00"])
def test_valor_de_qualquer_jeito(achados, digitado):
    assert achados([digitado])["achados"][digitado] == ["mil"]


@pytest.mark.parametrize("digitado, esperado", [
    ("100", ["cem"]),  # o valor inteiro: 100 não acha R$ 1.000,00
    ("10.000", ["dez_mil"]),
    ("150,50", ["quebrado"]),
    ("150,5", ["quebrado"]),
    ("maria 1000", ["mil"]),
    ("bia 1000", []),
    ("10", ["mil"]),  # o dia 10/11 (nenhum valor é R$ 10,00)
    ("R$", list(ITENS)),  # ainda digitando: não filtra
    ("joao", []),
    ("jose credito 3x", ["mil"]),
    ("5/12", ["cem"]),
    ("05/12/26", ["cem"]),
    ("debito", ["quebrado"]),
])
def test_pesquisa(achados, digitado, esperado):
    assert achados([digitado])["achados"][digitado] == esperado


def test_texto_da_barra(achados):
    assert achados([])["placeholder"] == "Nome, data, pagamento ou valor"
