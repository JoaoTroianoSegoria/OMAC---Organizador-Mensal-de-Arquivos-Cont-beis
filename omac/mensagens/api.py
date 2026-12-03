"""Parte da API do histórico de mensagens e da aba Lembretes → Mensagens (1.18.0)."""

from __future__ import annotations

from datetime import datetime

from ..contatos import contatos as ct
from ..dados import esquema
from ..nucleo import ApiBase, seguro
from ..texto import normalizar
from ..tratamentos import orto
from ..whatsapp import catalogo as cat
from . import avulsas as av
from . import historico as hs


class EnviadasApi(ApiBase):
    # --- Para os outros módulos --------------------------------------------------------

    def _mensagens_enviadas(self) -> list[dict]:
        return self._armazem.ler(esquema.MENSAGENS_ENVIADAS)["enviadas"]

    def _mensagens_da_pessoa(self, contato_id: str, nomes: dict[str, str]) -> list[dict]:
        """As últimas mensagens que a pessoa recebeu ou que eram sobre ela (ficha do paciente)."""
        dela = hs.filtrar(self._mensagens_enviadas(), pessoa=contato_id)
        return [hs.vista(x, nomes) for x in dela[:hs.ULTIMAS_NA_FICHA]] if dela else []

    # --- Histórico ------------------------------------------------------------------------

    @seguro
    def mensagens_registrar(self, dados: dict):
        """A pessoa confirmou que enviou ("Enviei"): entra no histórico com o dia e a hora de agora."""
        with self._armazem.editar(esquema.MENSAGENS_ENVIADAS) as d:
            item = hs.registrar(d["enviadas"], dados or {}, datetime.now())
        return {"registro": item}

    @seguro
    def mensagens_desfazer_registro(self, registro_id: str):
        with self._armazem.editar(esquema.MENSAGENS_ENVIADAS) as d:
            hs.remover(d["enviadas"], registro_id)
        return {}

    @seguro
    def mensagens_historico(self, filtros: dict | None = None):
        f = filtros or {}
        enviadas = self._mensagens_enviadas()
        nomes = self._nomes_dos_contatos()
        lista = hs.filtrar(enviadas, hs.data_valida(f.get("de")), hs.data_valida(f.get("ate")),
                           str(f.get("pessoa") or ""), str(f.get("tipo") or ""))
        return {"itens": [hs.vista(x, nomes) for x in lista], "total": len(enviadas),
                "pessoas": hs.pessoas(enviadas, nomes), "tipos": hs.tipos_usados(enviadas)}

    # --- Aba Mensagens: mensagens soltas -------------------------------------------------

    @seguro
    def mensagens_avulsas(self):
        contatos = self._lista_de_contatos()
        return {"topicos": av.topicos(self._cfg),
                "contatos": sorted(({"id": c["id"], "nome": c["nome"]} for c in contatos),
                                   key=lambda c: normalizar(c["nome"]))}

    def _consulta(self, paciente_id: str) -> str:
        t = orto.do_contato(self._armazem.ler(esquema.TRATAMENTOS)["tratamentos"], paciente_id)
        return orto.proxima_consulta(t, self._hoje()) if t else ""

    @seguro
    def mensagens_preparar_avulsa(self, tipo: str, modelos: dict, paciente_id: str):
        """O paciente e cada responsável, cada um com a mensagem pronta (o texto desta vez)."""
        av.certo(tipo)
        contatos = self._lista_de_contatos()
        paciente = ct.buscar(contatos, paciente_id)
        consulta = self._consulta(paciente_id)
        hoje = self._hoje()
        destinos = [{**d, "mensagem": av.montar(self._cfg, tipo, modelos, d["nome"], d["papel"], paciente["nome"],
                                                 hoje, consulta)}
                    for d in ct.destinos(contatos, paciente)]
        return {"id": paciente["id"], "nome": paciente["nome"], "destinos": destinos,
                "escolhido": ct.destino_escolhido(contatos, paciente)["contato_id"],
                "sem_consulta": tipo == cat.CONFIRMAR and not consulta,
                "desconhecidas": av.desconhecidas(tipo, modelos)}

    @seguro
    def mensagens_previa_avulsa(self, tipo: str, modelos: dict, paciente_id: str, destino_id: str = ""):
        """Como a mensagem fica para uma pessoa (a prévia da aba)."""
        r = self.mensagens_preparar_avulsa(tipo, modelos, paciente_id)
        if "erro" in r:
            return r
        destino = next((d for d in r["destinos"] if d["contato_id"] == (destino_id or r["escolhido"])), r["destinos"][0])
        return {"texto": destino["mensagem"], "destino": destino, "destinos": r["destinos"],
                "sem_consulta": r["sem_consulta"], "desconhecidas": r["desconhecidas"]}

    @seguro
    def mensagens_abrir_avulsa(self, paciente_id: str, destino_id: str, telefone: str, texto: str):
        if not str(texto or "").strip():
            return {"erro": "A mensagem está vazia."}
        return self._mensagem_para(paciente_id, destino_id, telefone, texto) or {}
