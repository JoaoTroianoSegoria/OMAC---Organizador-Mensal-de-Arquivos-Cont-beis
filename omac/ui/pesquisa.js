/* OMAC — Barra de pesquisa das listas (1.16.0): Atendimentos, Tratamentos, Contatos e Modelos.
 *
 * Cada tela diz só em quais colunas procurar; o jeito de procurar é um só:
 * - sem acento e sem diferença de maiúscula ("joao" acha "João");
 * - várias palavras: a linha precisa ter todas, em qualquer coluna ("maria pix", "limpeza 10/11");
 * - data com ou sem zero e com ou sem ano ("5/11", "05/11", "05/11/2026");
 * - número com pontuação de telefone também procura só pelos dígitos ("(61) 99999-1234").
 *
 * Coluna nova na pesquisa = um item a mais em `campos`; o texto de dentro da barra sai deles.
 */
"use strict";

const pesquisas = [];

/* `seletor`: o <input type="search">. `campos`: [{rotulo, valor: (item) => texto | [textos]}].
 * `aoMudar`: desenha de novo (chamado quando a pessoa para de digitar). */
function criarPesquisa(seletor, { campos, aoMudar, placeholder = "" }) {
  const campo = $(seletor);
  const p = {
    campo,
    campos,
    texto: "",
    termos: [],
    ativa: () => p.termos.length > 0,
    passa: (item) => p.termos.length === 0 || casa(p.termos, textosDoItem(campos, item)),
    limpar() {
      if (!campo.value && !p.texto) return;
      campo.value = "";
      mudou();
    },
  };
  const mudou = () => {
    p.texto = campo.value;
    p.termos = termosDaPesquisa(campo.value);
    aoMudar();
  };
  campo.placeholder = placeholder || textoDosCampos(campos);
  campo.addEventListener("input", depoisDeDigitar(mudou));
  campo.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || !campo.value) return;
    e.preventDefault();
    e.stopPropagation(); // dentro de uma janela, o Esc limpa a pesquisa e não fecha a janela
    p.limpar();
  });
  pesquisas.push(p);
  return p;
}

/* "Nome, data, tratamento ou pagamento" */
function textoDosCampos(campos) {
  const nomes = campos.map((c) => c.rotulo);
  const juntos = nomes.length > 1 ? `${nomes.slice(0, -1).join(", ")} ou ${nomes[nomes.length - 1]}` : nomes[0] || "";
  return juntos.charAt(0).toUpperCase() + juntos.slice(1);
}

const RE_DATA = /^(\d{1,2})\/(\d{1,2})(?:\/(\d{2}|\d{4}))?$/;
const RE_NUMERO_DE_TELEFONE = /^[\d()+.\-\s]+$/;

/* Cada termo: as formas que valem (qualquer uma casando, o termo casa). */
function termosDaPesquisa(textoDigitado) {
  // Só número com pontuação de telefone, mesmo com espaço: "(61) 99999-1234" é um termo só.
  const inteiro = textoDigitado.trim();
  if (RE_NUMERO_DE_TELEFONE.test(inteiro) && /\s/.test(inteiro) && inteiro.replace(/\D/g, "").length >= 3) {
    return [[normalizarNome(inteiro), inteiro.replace(/\D/g, "")]];
  }
  return normalizarNome(textoDigitado).split(" ").filter(Boolean).map((termo) => {
    const formas = [termo];
    const data = RE_DATA.exec(termo);
    if (data) {
      const [, dia, mes, ano] = data;
      const ddmm = `${dia.padStart(2, "0")}/${mes.padStart(2, "0")}`;
      formas[0] = ano ? `${ddmm}/${ano.length === 2 ? `20${ano}` : ano}` : ddmm;
    } else if (RE_NUMERO_DE_TELEFONE.test(termo)) {
      const digitos = termo.replace(/\D/g, "");
      if (digitos.length >= 3 && digitos !== termo) formas.push(digitos);
    }
    return formas;
  });
}

function textosDoItem(campos, item) {
  const textos = [];
  for (const c of campos) {
    const v = c.valor(item);
    for (const t of Array.isArray(v) ? v : [v]) if (t) textos.push(normalizarNome(t));
  }
  return textos;
}

function casa(termos, textos) {
  return termos.every((formas) => formas.some((f) => textos.some((t) => t.includes(f))));
}

/* Ctrl+F: vai para a barra de pesquisa da tela aberta (a que estiver à vista). */
function focarPesquisaDaTela() {
  const visivel = pesquisas.find((p) => p.campo.offsetParent !== null && !p.campo.closest("dialog:not([open])"));
  if (!visivel) return false;
  visivel.campo.focus();
  visivel.campo.select();
  return true;
}

/* O "Limpar pesquisa" da mensagem de nenhum resultado. */
function botaoLimparPesquisa(acao) {
  const b = Object.assign(document.createElement("button"), { type: "button", className: "btn btn-peq", textContent: "Limpar pesquisa" });
  b.dataset.acao = acao;
  return b;
}
