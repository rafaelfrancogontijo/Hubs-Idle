"""Testes que rodam sem o jogo e sem mexer nos arquivos do bot. Uso: python testes.py"""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import arquivo_seguro
import bestiario_modo
import perfil
import bosses
import explorar
import hunt
import imbuir
import morte
import obstaculos
import raros
import resumo
import vigia

try:
    import ia
    from motor import planejador_ia
except ImportError:                    # versão pública: sem IA
    ia = planejador_ia = None
COM_IA = unittest.skipUnless(ia, "versão sem IA")


class Arquivos(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.arq = Path(self.pasta.name) / "x.json"

    def tearDown(self):
        self.pasta.cleanup()

    def test_arquivo_estragado_usa_a_copia_e_nao_e_apagado(self):
        arquivo_seguro.gravar(self.arq, {"a": 1})
        arquivo_seguro.gravar(self.arq, {"a": 2})            # o .bak guarda {"a": 1}
        self.arq.write_text("{pela metade", encoding="utf-8")
        self.assertEqual(arquivo_seguro.ler(self.arq, {}), {"a": 1})
        arquivo_seguro.gravar(self.arq, {"a": 3})
        ruins = list(self.arq.parent.glob("*.ruim"))
        self.assertEqual(ruins[0].read_text(encoding="utf-8"), "{pela metade")
        self.assertEqual(arquivo_seguro.ler(self.arq, {}), {"a": 3})

    def test_threads_gravando_juntas_sem_erro_e_sem_perder_nada(self):
        """ERROS.md 19/12 (arquivo em uso): ED e MS anotavam ao mesmo tempo -> WinError 32 e 'Magic Shield errado'."""
        arquivo_seguro.gravar(self.arq, {})
        erros = []

        def anotar(n):
            try:
                for i in range(15):
                    with arquivo_seguro.travado(self.arq):
                        dados = arquivo_seguro.ler(self.arq, {})
                        dados[f"{n}-{i}"] = i
                        arquivo_seguro.gravar(self.arq, dados)
            except Exception as erro:          # noqa: BLE001
                erros.append(erro)

        threads = [threading.Thread(target=anotar, args=(n,)) for n in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(erros, [])
        self.assertEqual(len(arquivo_seguro.ler(self.arq, {})), 6 * 15)
        self.assertEqual(list(self.arq.parent.glob("*.tmp")), [])

    def test_arquivo_preso_por_um_instante_tenta_de_novo(self):
        original, falhas = arquivo_seguro.os.replace, []

        def preso(a, b):
            if len(falhas) < 3:
                falhas.append(1)
                raise PermissionError(32, "O arquivo já está sendo usado por outro processo")
            return original(a, b)

        with mock.patch.object(arquivo_seguro.os, "replace", preso), mock.patch.object(arquivo_seguro, "PAUSA", 0):
            arquivo_seguro.gravar(self.arq, {"a": 1})
        self.assertEqual(arquivo_seguro.ler(self.arq, {}), {"a": 1})

    def test_utamo_certo_nao_vira_falha_se_a_anotacao_falhar(self):
        b = mock.Mock(abas={"ED": object()})
        with mock.patch.dict("sys.modules", {"escudo": mock.Mock(arrumar=lambda *a, **k: True)}), \
                mock.patch.object(bosses.k, "usar", lambda *a: True), \
                mock.patch.object(bosses.cofre, "anotar_codigo", side_effect=PermissionError(32, "em uso")):
            self.assertTrue(bosses.utamo_sempre(b, "ED", "ED gelo+terra"))
        self.assertIn("não anotei", b.log.call_args[0][0])


class Bosses(unittest.TestCase):
    def setUp(self):            # nenhum teste mexe no registro de verdade
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        for alvo, valor in (("MORTES_DO_DIA", Path(pasta.name) / "mortes.json"), ("proteger", lambda *a: None),
                            ("restaurar_protecao", lambda *a: None)):
            patch = mock.patch.object(bosses, alvo, valor)
            patch.start()
            self.addCleanup(patch.stop)

    def test_boss_sem_fraqueza_fica_fora(self):
        b = mock.Mock(cfg={"bosses_pular": []})
        with mock.patch.object(bosses, "conhecidas", lambda n: n != "Zamulosh"):
            self.assertEqual(bosses.liberados(b, {"Zamulosh": "Disponível", "Gnomevil": "Disponível"}), ["Gnomevil"])

    def test_segunda_morte_do_dia_na_recuperacao_de_erro_para_os_bosses(self):
        aba = mock.Mock()
        aba.js.return_value = {"luta": True, "morto": False}
        b = mock.Mock(cfg={}, abas={c: aba for c in bosses.CHARS}, parar=threading.Event())
        b.estados.return_value = {c: {"cacando": False, "bless": "7/7"} for c in bosses.CHARS}
        preparados = []

        def quebra(_, boss):
            preparados.append(boss)
            raise RuntimeError("a tela sumiu")

        with tempfile.TemporaryDirectory() as pasta, \
                mock.patch.multiple(bosses, AQUI=Path(pasta), preparar_boss=quebra, disponivel=lambda *a: True,
                                    despachar_loot=mock.DEFAULT, voltar_ao_perfil=mock.DEFAULT,
                                    soltar_presos=lambda b: True, lutar=lambda *a: "morte", recolher=mock.DEFAULT):
            bosses.rodar(b, ["Gnomevil", "Mazoran", "Jaul"])
        # a 1a morte só tira aquele boss do dia; a 2a encerra: o terceiro não é tentado
        self.assertEqual(preparados, ["Gnomevil", "Mazoran"])


class Mortes(unittest.TestCase):
    def test_morte_fica_anotada_para_o_dono(self):
        with tempfile.TemporaryDirectory() as pasta, mock.patch.object(morte, "LISTA", Path(pasta) / "MORTES.md"):
            morte.anotar("ED", "Mazoran", "ficha", "14/12 21:00")
            morte.anotar("MS", "Gnomevil", None, "14/12 21:05")
            texto = morte.LISTA.read_text(encoding="utf-8")
        self.assertIn("**ED** em Mazoran: ficha salva", texto)
        self.assertIn("**MS** em Gnomevil: sem ficha", texto)


class BossesDepoisDeMorte(unittest.TestCase):
    def test_boss_onde_morreu_sai_do_dia_e_os_outros_continuam(self):
        with tempfile.TemporaryDirectory() as pasta, mock.patch.object(bosses, "MORTES_DO_DIA", Path(pasta) / "m.json"):
            self.assertEqual(bosses.registrar_morte("Plagirath"), 1)
            self.assertEqual(bosses.mortes_do_dia(), ["Plagirath"])
            self.assertEqual(bosses.registrar_morte("Jaul"), 2)
            b = mock.Mock(cfg={"bosses_pular": []})
            lista = {"Plagirath": "Dispon\u00edvel", "Zamulosh": "Dispon\u00edvel", "Jaul": "Dispon\u00edvel"}
            with mock.patch.object(bosses, "conhecidas", return_value=True):
                self.assertEqual(bosses.liberados(b, lista), ["Zamulosh"])


class MarcasDoPainel(unittest.TestCase):
    def com_marcas(self, marcas):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        arq = Path(pasta.name) / "raridade.json"
        arq.write_text(__import__("json").dumps(marcas), encoding="utf-8")
        return mock.patch.object(raros, "MARCAS", arq)

    def test_consumivel_marcado_fica_na_bolsa_e_nao_vende(self):
        with self.com_marcas({"ring of healing": "bolsa"}), mock.patch.object(raros, "config", return_value={}):
            self.assertEqual(raros.na_bolsa(), {"ring of healing"})
            self.assertTrue(raros.em_uso("ring of healing", {}))
            self.assertFalse(raros.marcar("ring of healing", "vender")[0])

    def test_mercado_nao_vai_para_a_loja(self):
        with self.com_marcas({"terra legs": "mercado"}):
            self.assertNotIn("terra legs", raros.a_vender({}))


class TelaRecarregando(unittest.TestCase):
    def bot(self, estado):
        falso = mock.Mock()
        falso.abas = {"ED": mock.Mock()}
        falso.tentar.return_value = estado
        return falso

    def anotadas(self, estado):
        with mock.patch.object(morte, "anotar") as anotar, mock.patch("hunt.time.sleep"):
            falso = self.bot(estado)
            hunt.Hunt.comprar_bless(falso, "ED")
        return [c for c in falso.tentar.call_args_list if c.args[1] is anotar]

    def test_tela_que_nao_carregou_nao_vira_morte(self):
        self.assertEqual(self.anotadas({"bless": None, "na_cidade": False}), [])

    def test_quem_tem_as_sete_nao_vira_morte(self):
        self.assertEqual(self.anotadas({"bless": "7/7", "na_cidade": True}), [])


class Resumo(unittest.TestCase):
    def test_soma_todo_gasto_e_todo_despacho(self):
        linhas = ["14/12 10:00:00  EK: collar of red plasma: gastei 140000, faltaram 0",
                  "14/12 10:00:01  MS: ring of healing: gastei 2000, faltaram 0",
                  "14/12 10:00:02  EK: despacho na ca\u00e7ada: Despachar por 1.000.000 gp",
                  "14/12 10:00:03  RP: despacho: Despachar por 500.000 gp",
                  "14/12 10:00:04  MORTE: ED em Mazoran. Anotado em MORTES.md",
                  "13/12 10:00:00  EK: sword ring: gastei 999, faltaram 0"]
        t = resumo.texto(linhas, "14/12")
        self.assertIn("Gasto em consum\u00edveis: 142.000 gp", t)
        self.assertIn("Loot despachado: 1.500.000 gp", t)
        self.assertIn("Mortes: 1 (ED em Mazoran)", t)

    def test_dias_disponiveis_ordenado_sem_duplicatas(self):
        linhas = [
            "13/12 01:08:07  inicio",
            "",
            "linha sem data 99/99 ",
            "12/12sem_espaco",
            "15/12 10:00:00  evento A",
            "14/12 09:00:00  evento B",
            "15/12 11:00:00  evento C",
        ]
        self.assertEqual(resumo.dias_disponiveis(linhas), ["15/12", "14/12", "13/12"])

    def test_resumo_mercado_agrupa_e_ordena_huntera_coin_primeiro(self):
        linhas_csv = [
            "",
            "cabecalho;invalido",
            "2026-12-13 01:09;sword ring;1000",
            "2026-12-13 01:10; Huntera Coin ;640000",
            "2026-12-13 02:00;alloy legs;50000",
            "2026-12-13 03:00;huntera coin;650001",
            "2026-12-13 03:05;sword ring;1501",
            "2026-12-13 04:00;item quebrado;abc",
        ]
        mercado = resumo.resumo_mercado(linhas_csv)
        self.assertEqual([m["item"] for m in mercado], ["huntera coin", "alloy legs", "sword ring"])
        self.assertEqual(
            mercado[0],
            {
                "item": "huntera coin",
                "ultimo": 650001,
                "min": 640000,
                "max": 650001,
                "media": 645000,
                "amostras": 2,
                "quando": "2026-12-13 03:00",
            },
        )
        self.assertEqual(mercado[2]["media"], 1250)
        self.assertEqual(mercado[2]["amostras"], 2)
        self.assertEqual(mercado[2]["quando"], "2026-12-13 03:05")

    def test_painel_dados_consolida_metricas_texto_e_mercado(self):
        linhas = [
            "15/12 10:00:00  EK: despacho: Despachar por 1.200.000 gp",
            "15/12 10:00:01  EK: sword ring: gastei 200000, faltaram 0",
            "15/12 10:00:02  medi\u00e7\u00e3o: 10.0 min: XP 10.4kk/h, saldo 600k/h, dano da party 4000/s",
            "15/12 10:10:02  medi\u00e7\u00e3o: 10.0 min: XP 10.6kk/h, saldo 700k/h, dano da party 4200/s",
            "15/12 10:20:00  MORTE: ED em Mazoran. Anotado em MORTES.md",
            "15/12 10:30:00  Deathstrike: EK: derrotado: 1x crystal",
            "15/12 10:31:00  Deathstrike: RP: derrotado: 1x crystal",
            "15/12 10:32:00  Gnomevil: EK: perdido: saiu",
            "15/12 10:35:00  RP: drop raro: energized limb (900.000 gp) -> Depot",
            "14/12 10:00:00  EK: despacho: Despachar por 100.000 gp",
        ]
        csv = ["2026-12-15 10:00;huntera coin;650000"]
        dados = resumo.painel_dados(linhas, "15/12", csv)
        self.assertEqual(dados["dia"], "15/12")
        self.assertEqual(dados["dias"], ["15/12", "14/12"])
        self.assertEqual(dados["loot_gp"], 1200000)
        self.assertEqual(dados["gasto_gp"], 200000)
        self.assertEqual(dados["lucro_gp"], 1000000)
        self.assertEqual(dados["xp_kk_h"], 10.5)
        self.assertEqual(dados["saldo_k_h"], 650)
        self.assertEqual(dados["mortes"], 1)
        self.assertEqual(dados["bosses_vencidos"], 1)
        self.assertEqual(dados["drops_raros"], 1)
        self.assertEqual(dados["texto"], resumo.texto(linhas, "15/12"))
        self.assertEqual(len(dados["mercado"]), 1)
        self.assertEqual(dados["mercado"][0]["item"], "huntera coin")

    def test_painel_dados_dia_ausente_entra_no_topo_e_sem_medicao(self):
        linhas = ["14/12 10:00:00  EK: despacho: Despachar por 100.000 gp"]
        dados = resumo.painel_dados(linhas, "16/12")
        self.assertEqual(dados["dias"], ["16/12", "14/12"])
        self.assertEqual(dados["loot_gp"], 0)
        self.assertEqual(dados["gasto_gp"], 0)
        self.assertEqual(dados["lucro_gp"], 0)
        self.assertEqual(dados["xp_kk_h"], 0.0)
        self.assertIsInstance(dados["xp_kk_h"], float)
        self.assertEqual(dados["saldo_k_h"], 0)
        self.assertEqual(dados["mortes"], 0)
        self.assertEqual(dados["bosses_vencidos"], 0)
        self.assertEqual(dados["drops_raros"], 0)
        self.assertEqual(dados["mercado"], [])


class Vigia(unittest.TestCase):
    def test_previsao_de_estoque_recomeca_depois_de_uma_compra(self):
        self.assertAlmostEqual(vigia.horas_restantes([[0, 10], [3600, 5], [7200, 100], [10800, 80]]), 4.0)
        self.assertIsNone(vigia.horas_restantes([[0, 10], [3600, 100]]))

    def test_imbuement_acabando(self):
        painel = [{"item": "h", "slots": ["h \u2014 slot 1: Powerful Void \u00b7 resta 30min"]}]
        self.assertEqual(vigia.imbuements_acabando(painel, [["helmet#0", "Void"]]), [("Void", 0.5)])
        self.assertEqual(vigia.horas_do_slot("x \u2014 slot 1: Powerful Strike \u00b7 resta 2h 30min"), 2.5)


class VigiaNaCacada(unittest.TestCase):
    def test_avisa_imbuement_e_estoque_acabando(self):
        aba = mock.Mock()
        aba.js.return_value = [{"item": "h", "slots": ["h \u2014 slot 1: Powerful Void \u00b7 resta 30min"]}]
        bot = mock.Mock(abas={c: aba for c in bosses.CHARS}, cfg={"itens": {"EK": [{"nome": "great mana potion", "minimo": 20}, {"nome": "might ring", "minimo": 20}]}})
        bot.plano_imbuements.return_value = [["helmet#0", "Void"]]
        with tempfile.TemporaryDirectory() as pasta, mock.patch.object(hunt, "AQUI", Path(pasta)), \
                mock.patch.object(hunt, "bolsa", side_effect=[[{"nome": "great mana potion", "qtd": 20}, {"nome": "might ring", "qtd": 20}]] + [[]] * 3 + [[{"nome": "great mana potion", "qtd": 5}, {"nome": "might ring", "qtd": 5}]] + [[]] * 3), \
                mock.patch.object(hunt.time, "time", side_effect=[0, 600]):
            (Path(pasta) / "conhecimento").mkdir()
            hunt.Hunt.vigiar_estoque(bot)
            hunt.Hunt.vigiar_estoque(bot)
        avisos = [c.args[0] for c in bot.log.call_args_list]
        self.assertIn("AVISO: EK: imbuement Void acaba em cerca de 30 min", avisos)
        self.assertIn("AVISO: EK: great mana potion acaba em cerca de 3 min (5 na Bolsa)", avisos)
        self.assertFalse([a for a in avisos if "might ring" in a])     # só se usa no boss: na caçada não avisa


class Ligacao(unittest.TestCase):
    def test_bot_tenta_de_novo_ate_conectar(self):
        bot = mock.Mock(parar=mock.Mock())
        bot.parar.is_set.side_effect = [False, False, False, False, True, True, True]
        bot.conectar.side_effect = [OSError("10061"), None]
        bot.passo.return_value = 0
        with mock.patch.object(hunt, "acordado"):
            hunt.Hunt.rodar(bot)
        self.assertEqual(bot.conectar.call_count, 2)
        bot.passo.assert_called_once()


class Imbuements(unittest.TestCase):
    PLANO = [("helmet#0", "Void"), ("weapon#0", "Strike")]

    def test_arma_sem_critico_aparece_como_faltando(self):
        painel = [{"item": "Zaoan helmet", "slots": ["Zaoan helmet — slot 1: Powerful Void · resta 13h"]},
                  {"item": "winterblade", "slots": ["winterblade — slot 1: Slot de imbuement vazio"]}]
        self.assertEqual(imbuir.faltando_no_painel(painel, self.PLANO, "winterblade"), ["Strike"])
        painel[1]["slots"] = ["winterblade — slot 1: Powerful Strike · resta 19h"]
        self.assertEqual(imbuir.faltando_no_painel(painel, self.PLANO, "winterblade"), [])

    def test_critico_entra_primeiro_para_qualquer_char(self):
        self.assertEqual(imbuir.com_critico([]), [("weapon#0", "Strike")])
        self.assertEqual(imbuir.com_critico([["helmet#0", "Void"], ["weapon#0", "Strike"]]),
                         [("weapon#0", "Strike"), ("helmet#0", "Void")])

    def test_painel_nao_lido_nao_vale_como_certo(self):
        self.assertIsNone(imbuir.faltando_no_painel([], self.PLANO, "winterblade"))


class Twitch(unittest.TestCase):
    def bot(self, respostas):
        bot = hunt.Hunt(lambda linha: None)
        aba = mock.Mock()
        aba.js.side_effect = respostas
        bot.abas = {"EK": aba}
        bot.avisos = []
        bot.log = bot.avisos.append
        return bot

    def test_reabre_o_video_fechado_na_cidade(self):
        bot = self.bot(["abri a janela", "pedi o vídeo", "aberto"])
        with mock.patch.object(hunt.time, "sleep"):
            bot.conferir_twitch({"EK": {"cacando": False, "twitch": []}})
        self.assertEqual(bot.avisos, ["EK: vídeo da Twitch reaberto"])

    def test_na_cidade_so_cobra_stamina_e_cacando_cobra_os_tres(self):
        bot = self.bot(["aberto", "aberto"])
        bot.conferir_twitch({"EK": {"cacando": False, "twitch": ["stamina"]}})
        self.assertEqual(bot.avisos, [])
        bot.conferir_twitch({"EK": {"cacando": True, "twitch": ["stamina"]}})
        self.assertEqual(bot.avisos, ["AVISO: EK: falta o bônus da Twitch de loot, seguidor"])


@COM_IA
class Modelo(unittest.TestCase):
    def test_nao_clica_se_a_tela_mudou(self):
        botao = {"i": 3, "texto": "OK", "janela": "Aviso"}
        pagina = mock.Mock()
        pagina.js.side_effect = ["visible", [botao], False]     # aba visível; lista os botões; no clique, a conferência falha
        with mock.patch.object(ia, "decidir", lambda *a: ("um aviso", 0)):
            self.assertIn("não cliquei", ia.destravar(pagina, "teste"))

    def test_aba_escondida_nao_chama_o_modelo(self):
        pagina = mock.Mock()
        pagina.js.return_value = "hidden"
        with mock.patch.object(ia, "decidir", side_effect=AssertionError("não devia chamar")):
            self.assertIn("escondida", ia.destravar(pagina, "teste"))



class Obstaculos(unittest.TestCase):
    def test_conta_no_log_o_que_clicou(self):
        pagina = mock.Mock()
        pagina.js.return_value = {"botao": "Fechar", "janela": "Patch notes"}
        self.assertIn("cliquei em 'Fechar'", obstaculos.fechar(pagina, "teste"))

    def test_sem_botao_seguro_nao_clica(self):
        pagina = mock.Mock()
        pagina.js.return_value = None
        self.assertIn("nada clicado", obstaculos.fechar(pagina, "teste"))

    def test_lista_nao_tem_botao_que_gasta_ou_apaga(self):
        for proibido in ("Comprar", "Vender", "Apagar", "Confirmar", "Imbuir", "Entrar", "Levantar juntos"):
            self.assertNotIn(proibido, obstaculos.ORDEM)


class NomesDosPersonagens(unittest.TestCase):
    def aba(self, vaga, topo):
        pagina = mock.Mock()
        pagina.js.side_effect = lambda js: ("" if "innerText" in js else vaga if "getItem('hub_conta')" in js
                                            else topo if "header-character-name" in js else None)
        return pagina

    def test_le_o_nome_de_cada_conta_do_hub_e_ignora_a_farm(self):
        abas = {"a": self.aba("EK", "Fayre Knight"), "b": self.aba("FARM", "Outro")}
        with mock.patch.dict(explorar.CHARS), \
                mock.patch.object(explorar, "listar_paginas", lambda: [{"webSocketDebuggerUrl": u} for u in abas]), \
                mock.patch.object(explorar, "Pagina", lambda url: abas[url]):
            self.assertEqual(list(explorar.contas(False)), ["EK"])
            self.assertEqual(explorar.CHARS["EK"], "Fayre Knight")
            self.assertEqual(hunt.NOMES["EK"], "Fayre Knight")


class TimeQueEstiverLogado(unittest.TestCase):
    def bot(self, logados, **hunt_cfg):
        bot = hunt.Hunt(lambda linha: None)
        bot.cfg = {"hunt": {"lider": "EK", **hunt_cfg}}
        bot.avisos = []
        bot.log = bot.avisos.append
        with mock.patch.object(hunt, "contas", lambda: {c: mock.Mock() for c in logados}):
            bot.conectar()
        return bot

    def setUp(self):
        self.addCleanup(hunt.CHARS.__setitem__, slice(None), list(hunt.CHARS))

    def test_usa_so_as_contas_logadas(self):
        bot = self.bot(["ED", "EK"])
        self.assertEqual(hunt.CHARS, ["EK", "ED"])
        self.assertEqual((bot.lider(), bot.seguidores()), ("EK", ["ED"]))
        self.assertFalse(bot.pode_fazer_bosses())

    def test_sem_ek_outro_lidera_e_sozinho_nao_monta_party(self):
        bot = self.bot(["MS", "RP"])
        self.assertEqual(bot.lider(), "MS")
        bot = self.bot(["ED"])
        self.assertTrue(bot.formar_party())

    def test_conta_que_some_depois_nao_encolhe_o_time(self):
        bot = self.bot(["EK", "ED"])
        with mock.patch.object(hunt, "contas", lambda: {"EK": mock.Mock()}), self.assertRaises(RuntimeError):
            bot.conectar()

    def acompanhar(self, bot, vagas, logados):
        bot.vagas_do_hub = lambda: vagas
        with mock.patch.object(hunt, "contas", lambda: {c: mock.Mock() for c in logados}):
            bot.acompanhar_contas()
        return list(hunt.CHARS)

    def test_conta_tirada_sai_e_conta_criada_entra(self):
        bot = self.bot(["EK", "RP", "ED", "MS"])
        self.assertEqual(self.acompanhar(bot, ["EK", "RP", "ED"], ["EK", "RP", "ED"]), ["EK", "RP", "ED"])
        bot.olhei_contas = 0
        self.assertEqual(self.acompanhar(bot, list(hunt.TODOS), ["EK", "RP", "ED"]), ["EK", "RP", "ED"])   # MS sem login
        bot.olhei_contas = 0
        self.assertEqual(self.acompanhar(bot, list(hunt.TODOS), list(hunt.TODOS)), list(hunt.TODOS))

    def test_bosses_so_com_os_quatro_e_a_lista_do_dono(self):
        self.assertTrue(self.bot(list(hunt.TODOS), preparo_completo=True).pode_fazer_bosses())
        self.assertFalse(self.bot(list(hunt.TODOS)).pode_fazer_bosses())


class BestiarioDesligado(unittest.TestCase):
    def restaurar(self, local_agora):
        estado = {"original": "Grounds", "atual": "Warzone 3"}
        with mock.patch.object(bestiario_modo, "ler_estado", lambda: estado), \
                mock.patch.object(bestiario_modo, "_gravar", lambda *a: None), \
                mock.patch.object(bestiario_modo, "local_do_config", lambda: local_agora), \
                mock.patch.object(bestiario_modo, "definir_local", lambda l: True):
            return bestiario_modo.restaurar()

    def test_volta_para_o_local_de_antes(self):
        self.assertEqual(self.restaurar("Warzone 3"), "Grounds")

    def test_caçada_escolhida_a_mao_fica(self):
        self.assertIsNone(self.restaurar("Summer Court"))


class TestaJanelaDeRaros(unittest.TestCase):
    def test_horas_atras_e_virada_de_ano(self):
        import datetime
        agora = datetime.datetime(2026, 1, 2, 10, 0)
        self.assertAlmostEqual(raros.horas_atras("02/01 08:00", agora), 2)
        self.assertAlmostEqual(raros.horas_atras("31/12 10:00", agora), 48)       # ano anterior
        self.assertIsNone(raros.horas_atras("lixo", agora))


class TestaAnaliseMorteEPerfil(unittest.TestCase):
    def test_analisar_morte_hitkill_e_sem_utamo(self):
        import morte
        ficha = "Ficha da morte\nGolpes que Acertaram:\n2255 de dano de Gelo (Plagirath)\n300 de dano de Fogo"
        with mock.patch.object(morte, "gravar") as gravar_mock, \
             mock.patch.object(morte, "ler", return_value={}):
            r = morte.analisar(ficha, onde="Plagirath")
        self.assertTrue(r["hitkill"])
        self.assertTrue(r["sem_utamo"])
        self.assertEqual(r["elemento_letal"], "Gelo")
        self.assertEqual(r["maior_golpe"], 2255)
        gravar_mock.assert_called_once()

    def test_coerencia_perfil(self):
        import json, tempfile, pathlib, perfil
        with tempfile.TemporaryDirectory() as tmp:
            p = pathlib.Path(tmp)
            est_arq = p / "estimativas.json"
            med_arq = p / "medicoes.jsonl"
            est_arq.write_text(json.dumps({"Asuras": {"xp": 1000000, "saldo": 500000}}), encoding="utf-8")
            med_arq.write_text(json.dumps({"local": "Asuras", "min": 10, "xp_bruta_h": 1100000, "saldo_h": 550000}) + "\n", encoding="utf-8")
            with mock.patch.object(perfil, "ESTIMATIVAS_ARQ", est_arq), \
                 mock.patch.object(perfil, "AQUI", p):
                (p / "conhecimento").mkdir(exist_ok=True)
                (p / "conhecimento" / "medicoes.jsonl").write_text(med_arq.read_text(encoding="utf-8"), encoding="utf-8")
                c = perfil.coerencia("Asuras")
        self.assertIsNotNone(c)
        self.assertTrue(c["coerente"])
        self.assertEqual(c["desvio_xp_pct"], 10.0)

    def test_plano_rotacao_burst_e_sd(self):
        import bosses
        res = {"Físico": 100, "Fogo": 50, "Terra": 110, "Energia": 50, "Gelo": 50, "Sagrado": 100, "Morte": 100}
        pl = bosses.plano(None, res)
        ed = pl["barras"]["ED"]
        # Eternal Winter (1202 * 0.5 = 601)? Wait: SD é 864, mas se Gelo for 80% (1202*0.8=961 > 864) entra mesmo com Terra 110%!
        res2 = {"Físico": 100, "Fogo": 80, "Terra": 110, "Energia": 50, "Gelo": 80, "Sagrado": 100, "Morte": 100}
        ed2 = bosses.plano(None, res2)["barras"]["ED"]
        self.assertIn("Eternal Winter", ed2)
        self.assertNotIn("Strong Terra Strike", ed)
        self.assertEqual(ed[-1], "Sudden Death Rune")

    def test_transferir_gold_reserva_5kk(self):
        import transferir_gold
        self.assertEqual(transferir_gold.calcular_excedente(4_999_999), 0)
        self.assertEqual(transferir_gold.calcular_excedente(5_000_000), 0)
        self.assertEqual(transferir_gold.calcular_excedente(17_471_299), 12_471_299)


class TestaPodeDespacharBolsaCheia(unittest.TestCase):
    def _rodar(self, retorno_marcar):
        bot = mock.Mock(abas={"ED": mock.Mock()}, cfg={"itens": {"ED": [{"nome": "might ring"}]}, "guardar": {}})
        bot.protegidos.return_value = {"might ring"}
        with mock.patch.object(hunt, "mochila", return_value=[{"nome": "might ring"}]), \
             mock.patch.object(hunt, "bolsa", return_value=[]), \
             mock.patch.object(hunt, "equipados", return_value=[]), \
             mock.patch.object(raros, "marcar_destinos_despacho", return_value=retorno_marcar) as marcar_mock:
            ok = hunt.Hunt.pode_despachar(bot, "ED")
        return ok, bot, marcar_mock

    def test_bolsa_cheia_libera_quando_ficaram_vai_pro_depot(self):
        ok, bot, marcar_mock = self._rodar({"might ring": "já era Depot"})
        self.assertTrue(ok)
        marcar_mock.assert_called_once_with(bot.abas["ED"], {"might ring": "Depot"})
        bot.log.assert_called_with("ED: Bolsa cheia; might ring vai para o Depot no despacho")

    def test_bolsa_cheia_bloqueia_quando_nao_marcou_depot(self):
        ok, bot, marcar_mock = self._rodar({})
        self.assertFalse(ok)
        marcar_mock.assert_called_once_with(bot.abas["ED"], {"might ring": "Depot"})
        bot.log.assert_called_with("AVISO: ED: não despachei, ainda na Mochila: might ring. Bolsa cheia?")


class TestaAprendizadoMorte(unittest.TestCase):
    def test_analisar_ficha_multilinha_real(self):
        import morte
        texto = (
            "Ficha da morte\n\n"
            "13/12/2026, 11:54:44·Morto por Razzagorn\n\n"
            "Os Golpes que Acertaram\n"
            "-38.0s\nRazzagorn\n98\n"
            "-0.0s\nRazzagorn\n378\n"
            "-0.0s\nRazzagorn\n532\n"
            "-0.0s\nRazzagorn\n1.230\n"
        )
        with mock.patch.object(morte, "gravar") as gravar_mock, \
             mock.patch.object(morte, "ler", return_value={}):
            r = morte.analisar(texto, onde="Razzagorn")
        self.assertIsNotNone(r)
        self.assertEqual(r["maior_golpe"], 1230)
        self.assertEqual(r["combo_letal"], 2140)
        self.assertTrue(r["hitkill"])
        self.assertFalse(r["sem_utamo"])
        self.assertEqual(r["morto_por"], "Razzagorn")
        gravar_mock.assert_called_once()

    def test_limite_fuga_sobe_para_50_com_hitkill(self):
        import morte
        with mock.patch.object(morte, "protecao_recomendada", return_value={"hitkill": True}):
            self.assertEqual(bosses.limite_fuga("Plagirath"), 50)
        with mock.patch.object(morte, "protecao_recomendada", return_value={}):
            self.assertEqual(bosses.limite_fuga("Gnomevil"), 35)


class TestaUtamoEReceita(unittest.TestCase):
    def test_mago_nunca_troca_para_conjunto_sem_utamo(self):
        b = mock.Mock()
        b.utamo_ok = {"MS": {"luta": "B energia SD", "caminho": "R energia energia"}}
        self.assertEqual(bosses.conjunto_com_utamo(b, "MS", "B energia SD", True), "B energia SD")
        self.assertEqual(bosses.conjunto_com_utamo(b, "MS", "Bosses", True), "B energia SD")      # não verificado: usa o seguro
        self.assertEqual(bosses.conjunto_com_utamo(b, "MS", "Bosses", False), "R energia energia")
        self.assertIsNone(bosses.conjunto_com_utamo(mock.Mock(utamo_ok={}), "ED", "B terra SD", True))
        self.assertEqual(bosses.conjunto_com_utamo(b, "EK", "Bosses", True), "Bosses")           # EK e RP não precisam

    def test_receita_descarta_elemento_pior_que_outro_disponivel(self):
        res = {"Físico": 100, "Fogo": 100, "Terra": 100, "Energia": 100, "Gelo": 100, "Sagrado": 100, "Morte": 100}
        with mock.patch.object(bosses.cofre, "ler", return_value={"boss": {"X": {"MS": ["MS fogo", "B fogo SD"]}}}):
            with mock.patch.object(bosses, "resistencias", return_value={**res, "Fogo": 90, "Energia": 110}):
                self.assertIsNone(bosses.receita("X", "MS"))                    # energia 20 pontos acima do fogo usado
            with mock.patch.object(bosses, "resistencias", return_value={**res, "Fogo": 100, "Energia": 103}):
                self.assertIsNotNone(bosses.receita("X", "MS"))                 # dentro do empate: mantém
            with mock.patch.object(bosses, "resistencias", return_value={**res, "Fogo": 60}):
                self.assertIsNone(bosses.receita("X", "MS"))                    # resistido: descarta (regra antiga)


class TestaMotorZeroBot(unittest.TestCase):
    def test_inventario_usa_imbuement_panel_e_filtra_vazios(self):
        from motor import inventario
        pag = mock.Mock()
        # Simula paperdoll sem winterblade lida por hover, mas winterblade visível no painel de imbuement
        pag.js.side_effect = [
            {"invOk": True, "visiveis": 1},
            {"invOk": True, "visiveis": 1},
            [{"usado": False, "nome": "", "qtd": 1}],
            None,
            {"invOk": True, "visiveis": 1},
            [{"usado": True, "nome": "sword ring", "qtd": 1}],
            ["Zaoan helmet", "winterblade"],
        ]
        itens = inventario.ler_equipados(pag)
        validos = inventario.nomes_equipados_validos(itens)
        self.assertIn("winterblade", validos)
        self.assertIn("sword ring", validos)
        self.assertNotIn("", validos)

        pag_fast = mock.Mock()
        pag_fast.js.return_value = ["Zaoan helmet", "winterblade"]
        self.assertTrue(inventario.esta_equipado(pag_fast, "winterblade"))

    def test_copia_da_arma_tier_e_strike(self):
        from motor import inventario as inv
        self.assertEqual(inv.tier_e_strike("winterblade\nAtaque: 10\nClassificação: 3\nPowerful Strike (20 horas)"), (0, 20))
        self.assertEqual(inv.tier_e_strike("winterblade\nTier: 2\nSlot de imbuement vazio"), (2, 0))
        self.assertEqual(inv.escolher_copia((0, 0), [(0, 20)]), 0)            # a guardada tem crítico: veste
        self.assertEqual(inv.escolher_copia((0, 0), [(1, 5), (3, 2)]), 1)     # com crítico: maior tier
        self.assertEqual(inv.escolher_copia((1, 0), [(0, 0)]), None)          # nenhuma com crítico: imbui a equipada (tier maior)
        self.assertEqual(inv.escolher_copia((0, 0), [(2, 0)]), 0)             # nenhuma com crítico: veste a de tier maior e imbui

    def test_escudo_condicao_nativa_shield_e_hp90(self):
        from motor import escudo
        self.assertEqual(escudo.atributo_e_condicao(True), ("shield", 100, ["Você Magic shield menor ou igual a 100 %"]))
        self.assertEqual(escudo.atributo_e_condicao(False), ("health", 90, ["Você HP menor ou igual a 90 %"]))
        self.assertEqual(escudo.atributo_e_condicao(True, 60)[1], 100)   # boss: Utamo 100% do tempo

    def test_defesa_preventiva_boss_alto_risco_sem_morte_previa(self):
        from motor import defesa
        pl = defesa.plano_boss("Alptramun", {}, historico_mortes={})
        self.assertEqual(pl.utamo_modo, "shield")
        self.assertEqual(pl.utamo_limite, 100)
        self.assertTrue(pl.desligar_haste)
        self.assertIn("might ring", pl.aneis)
        self.assertIn("stone skin amulet", pl.colares)
        self.assertEqual(pl.limite_fuga_hp, 50)
        self.assertEqual(defesa.IMBUEMENT_PROTECAO["Gelo"], "Quara Scale")

    def test_imbuements_recusa_persistida_por_arma(self):
        from motor import imbuements
        with tempfile.TemporaryDirectory() as tmp:
            arq = Path(tmp) / "recusados.json"
            imbuements.registrar_recusa("MS", "dream blossom staff", "Strike", caminho=arq)
            self.assertTrue(imbuements.esta_recusado("MS", "dream blossom staff", "Strike", caminho=arq))
            self.assertFalse(imbuements.esta_recusado("MS", "energized limb", "Strike", caminho=arq))
            filtrados = imbuements.filtrar_plano("MS", [("weapon#0", "Strike"), ("helmet#0", "Void")], "dream blossom staff", caminho=arq)
            self.assertEqual(filtrados, [("helmet#0", "Void")])

    def test_checklist_suprimento_critico_e_leitura_incompleta(self):
        from motor import checklist
        pag_incompleta = mock.Mock()
        pag_incompleta.js.side_effect = [
            {"invOk": True, "visiveis": 2},
            {"invOk": True, "visiveis": 2},
            [{"nome": "", "qtd": 1}, {"nome": "collar of green plasma", "qtd": 1}],
        ] * 3
        cfg = {"itens": {"ED": [{"nome": "collar of green plasma", "minimo": 10}]}, "limites": {"repor_na_cacada_minimo": 2}}
        # Leitura com nome vazio nunca aciona volta à cidade por falso zero
        with mock.patch("motor.inventario.time.sleep"):
            self.assertEqual(checklist.suprimentos_criticos({"ED": pag_incompleta}, cfg), [])

        pag_baixa = mock.Mock()
        pag_baixa.js.side_effect = [
            {"invOk": True, "visiveis": 1},
            {"invOk": True, "visiveis": 1},
            [{"nome": "collar of green plasma", "qtd": 1, "usado": False}],
        ]
        self.assertEqual(checklist.suprimentos_criticos({"ED": pag_baixa}, cfg), ["ED com 1x collar of green plasma (mínimo crítico 2)"])
        # Item só de boss (dono, 20/12) não tira da caçada
        pag_boss = mock.Mock()
        pag_boss.js.side_effect = [{"invOk": True, "visiveis": 1}, {"invOk": True, "visiveis": 1}, [{"nome": "stone skin amulet", "qtd": 0, "usado": False}]]
        cfg_boss = {"itens": {"EK": [{"nome": "stone skin amulet", "minimo": 10}, {"nome": "might ring", "minimo": 20}]}, "limites": {"repor_na_cacada_minimo": 2}}
        self.assertEqual(checklist.suprimentos_criticos({"EK": pag_boss}, cfg_boss), [])

    def test_maquina_timer_sessao_e_estados(self):
        from motor import maquina
        from motor.modelos import EstadoBot
        self.assertEqual(maquina.tempo_sessao_esgotado(1000.0, {"limites": {"rodar_horas": 5}}, agora=1000.0 + 4 * 3600), (False, 4.0))
        self.assertEqual(maquina.tempo_sessao_esgotado(1000.0, {"limites": {"rodar_horas": 5}}, agora=1000.0 + 5.1 * 3600)[0], True)
        self.assertEqual(maquina.inferir_estado({"EK": {"cacando": True}, "ED": {"cacando": True}}), EstadoBot.CACANDO)
        self.assertEqual(maquina.inferir_estado({"EK": {"reconectando": True}}), EstadoBot.RECONECTANDO)

    @COM_IA
    def test_planejador_ia_rejeita_alucinacao_e_aceita_valido(self):
        ruins = planejador_ia.validar_recomendacao({
            "risco_hitkill": True,
            "imbuement_protecao": "Escudo Inventado",
            "colar": "Colar Falso",
            "justificativa": "teste",
        })
        self.assertIsNotNone(ruins)
        self.assertIsNone(ruins["imbuement_protecao"])
        self.assertIsNone(ruins["colar"])
        bom = planejador_ia.validar_recomendacao({
            "risco_hitkill": True,
            "imbuement_protecao": "Quara Scale",
            "colar": "Stone Skin Amulet",
            "justificativa": "Gelo e físico altos",
        })
        self.assertEqual(bom["imbuement_protecao"], "Quara Scale")
        self.assertEqual(bom["colar"], "stone skin amulet")

    def test_cotacao_ofertas_dragon_hide(self):
        import comprar
        tela_sulphur = (
            "OFERTAS DE VENDA | VENDEDOR\tQTD\tPREÇO\tTOTAL | "
            "Anonymous\t1\t139.996\t139.996 | Anonymous\t6\t139.997\t839.982 | Anonymous\t10\t139.998\t1.399.980"
        )
        custo, menor = comprar.calcular_custo_ofertas(tela_sulphur, 5)
        self.assertEqual(menor, 139_996)
        self.assertEqual(custo, 139_996 + 4 * 139_997)
        sem_estoque, _ = comprar.calcular_custo_ofertas("OFERTAS DE VENDA | Anonymous\t2\t50.000\t100.000", 5)
        self.assertIsNone(sem_estoque)

    @COM_IA
    def test_protecao_fogo_ignorada_em_defesa_e_ia(self):
        from motor import defesa
        cfg_fogo = {"hunt": {"risco_hitkill": False}, "imbuements": {"protecoes_ignoradas": ["Dragon Hide"]}}
        pl_fogo = defesa.plano_hunt("Summer Court", cfg_fogo, fichas_monstros={"Hellfire Fighter": {"vida": 1000}})
        self.assertEqual(pl_fogo.imbuements_protecao, [])
        self.assertIn("Dragon Hide", pl_fogo.motivo)
        pl_gelo = defesa.plano_hunt("Ice Library", cfg_fogo, fichas_monstros={"Ice Golem": {"vida": 1000}})
        self.assertEqual(pl_gelo.imbuements_protecao, [("armor#0", "Quara Scale")])
        ia_fogo = planejador_ia.validar_recomendacao(
            {"risco_hitkill": True, "imbuement_protecao": "Dragon Hide", "colar": "magma amulet", "justificativa": "fogo"},
            cfg=cfg_fogo,
        )
        self.assertIsNotNone(ia_fogo)
        self.assertIsNone(ia_fogo["imbuement_protecao"])
        self.assertEqual(ia_fogo["colar"], "magma amulet")

    def test_imbuir_aborta_protecao_cara_antes_de_comprar(self):
        import comprar
        pag = mock.Mock()
        pag.js.return_value = [{"nome": "draken sulphur", "tem": 0, "pede": 5}]
        avisos = []
        with mock.patch.object(imbuir, "PLANO", [("armor#0", "Quara Scale")]), \
             mock.patch.object(imbuir, "LOG", avisos.append), \
             mock.patch.object(imbuir, "selecionar", return_value="ok"), \
             mock.patch.object(imbuir, "fechar_janelas"), \
             mock.patch("motor.inventario.ler_imbuement_equipados", return_value=[]), \
             mock.patch("motor.imbuements.protecoes_ignoradas", return_value=set()), \
             mock.patch("motor.imbuements.limites_protecao", return_value=(1_000_000, 500_000)), \
             mock.patch("motor.imbuements.esta_recusado", return_value=False), \
             mock.patch("motor.imbuements.limpar_recusa"), \
             mock.patch.object(comprar, "cotar_item", return_value=(900_000, 180_000)) as cotar_mock, \
             mock.patch.object(imbuir, "comprar") as comprar_mock, \
             mock.patch("imbuir.time.sleep"):
            ok = imbuir.imbuir("EK", pag)
        self.assertTrue(ok)
        cotar_mock.assert_called_once_with(pag, "draken sulphur", 5)
        comprar_mock.assert_not_called()
        self.assertTrue(any("ignorado antes de comprar" in msg for msg in avisos))

    def test_raros_lidos_usa_ler_slots_sem_uncaught(self):
        import itens
        self.assertNotIn("%s", itens.JS)
        pag = mock.Mock()
        with mock.patch("motor.inventario.ler_slots", return_value=[
            {"nome": "yellow gem\nValor no leilão: 1.000", "qtd": 3, "usado": False},
        ]) as ler_mock:
            lidos = raros.lidos(pag)
        ler_mock.assert_called_once_with(pag, ".inventory-backpack .slot", nome_completo=True)
        self.assertEqual(lidos[0]["nome"], "yellow gem")
        self.assertEqual(lidos[0]["valor"], 1000)


class MicroDoBoss(unittest.TestCase):
    def teste(self, ligado=True):
        import bosses
        return bosses.MicroBoss({"micro_boss": {"ligado": ligado}})

    def est(self, hp_ed, chefe=True):
        return {"ED": {"hp": hp_ed, "chefe": chefe, "morto": False}, "MS": {"hp": 100, "chefe": chefe, "morto": False}}

    def test_desligado_nao_faz_nada(self):
        m = self.teste(False)
        m.atualizar(self.est(100), 0)
        self.assertEqual(m.atualizar(self.est(40), 1), set())

    def test_queda_afasta_e_depois_volta(self):
        m = self.teste()
        self.assertEqual(m.atualizar(self.est(100), 0), set())
        self.assertEqual(m.atualizar(self.est(70), 1), {"ED"})         # perdeu 30 pontos: afasta
        self.assertEqual(m.atualizar(self.est(72), 4), {"ED"})         # ainda dentro da margem
        self.assertEqual(m.atualizar(self.est(75), 8), set())          # 7 s sem queda: volta ao EK

    def test_sem_boss_na_tela_nao_afasta(self):
        m = self.teste()
        m.atualizar(self.est(100, chefe=False), 0)
        self.assertEqual(m.atualizar(self.est(50, chefe=False), 1), set())


class ModoBestiario(unittest.TestCase):
    """O plano do dono: caçadas em ordem, nível de Bestiary por caçada, local do config restaurado no fim."""

    def setUp(self):
        import bestiario_modo as bm
        self.bm = bm
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "conhecimento").mkdir()
        (self.tmp / "config.json").write_text('{"hunt": {"local": "Grounds of Damnation", "dificuldade": "maxima"}}', encoding="utf-8")
        self.patches = [mock.patch.object(bm, "AQUI", self.tmp), mock.patch.object(bm, "PLANO", self.tmp / "conhecimento" / "plano.json"),
                        mock.patch.object(bm, "ESTADO", self.tmp / "conhecimento" / "estado.json")]
        for p in self.patches:
            p.start()
        self.logs = []
        self.bot = mock.Mock(abas={}, log=self.logs.append)

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def plano(self, **kw):
        self.bm._gravar(self.bm.PLANO, {"ativo": True, "cacadas": [{"local": "A", "nivel": 2}, {"local": "B", "nivel": 3}], **kw})

    def resultado(self, local, nivel, completa):
        return {"local": local, "nivel": nivel, "completa": completa, "monstros": ["M"], "ausentes": [], "erros": [], "bloqueios": [],
                "faltam": [] if completa else ["EK: M"], "chars": {"EK": {"M": {"nivel": nivel if completa else 0, "abates": 1}}}}

    def test_nivel_e_a_fase_menos_um(self):
        class P:                                   # ficha: Fase 2 atual = 1 fase vale; Fase 1 pronta/atual = nível 0
            def __init__(s, n): s.n = n
            def js(s, e):
                if "h2" in e and "innerText" in e: return {"nome": "M", "n": s.n, "pronta": False, "botao": False, "custo": "", "texto": "TOTAL DE ABATES\n💀\n6.014"}
                return True
            def esperar(s, *a, **k): return True
        r = self.bm.ler_monstro(P(2), "M")
        self.assertEqual((r["nivel"], r["abates"]), (1, 6014))
        self.assertEqual(self.bm.ler_monstro(P(1), "M")["nivel"], 0)

    def test_vai_para_a_primeira_incompleta_e_guarda_a_completa(self):
        self.plano()
        chamadas = []
        def falso(abas, local, nivel, *a, **k):
            chamadas.append(local)
            return self.resultado(local, nivel, local == "A")
        with mock.patch.object(self.bm, "conferir", falso):
            self.assertEqual(self.bm.escolher(self.bot), "B")
            self.assertEqual(self.bm.escolher(self.bot), "B")
        self.assertEqual(chamadas, ["A", "B", "B"])           # A completa não é lida de novo
        self.assertEqual(self.bm.ler_estado()["original"], "Grounds of Damnation")

    def test_plano_pronto_desliga_e_o_local_antigo_volta(self):
        self.plano()
        with mock.patch.object(self.bm, "conferir", lambda abas, local, nivel, *a, **k: self.resultado(local, nivel, True)):
            self.assertIsNone(self.bm.escolher(self.bot))
        self.assertFalse(self.bm.ativo())
        self.assertTrue(self.bm.definir_local("B"))
        self.assertEqual(self.bm.restaurar(), "Grounds of Damnation")
        self.assertEqual(self.bm.local_do_config(), "Grounds of Damnation")
        self.assertIsNone(self.bm.restaurar())                # só uma vez

    def test_definir_local_so_muda_o_local(self):
        self.assertTrue(self.bm.definir_local('Rotworm "Cave"'))
        cfg = json.loads((self.tmp / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["hunt"], {"local": 'Rotworm "Cave"', "dificuldade": "maxima"})

    def test_modo_desligado_nao_lê_nada(self):
        self.plano(ativo=False)
        with mock.patch.object(self.bm, "conferir", side_effect=AssertionError("não devia ler")):
            self.assertIsNone(self.bm.escolher(self.bot))


class BotDaFarm(unittest.TestCase):
    """O bot separado da FARM decide só pelo estado da tela dela."""

    def bot(self, **estado):
        import bot_farm
        base = {"cacando": False, "na_cidade": True, "carga": 0.1, "stamina": 11.0, "bless": "5/5", "twitch": [], "party": 0, "reconectando": False}
        b = bot_farm.BotFarm()
        b.conf = {**bot_farm.PADRAO}
        b.p = mock.Mock()
        b.p.js.return_value = {**base, **estado}
        b.log = mock.Mock()
        for nome in ("treinar", "sair_da_cacada", "fechar_popups", "despachar_na_cacada"):
            setattr(b, nome, mock.Mock(return_value=True))
        return b

    def passo(self, b):
        import bot_farm
        with mock.patch.object(bot_farm, "bloquear"), mock.patch.object(bot_farm, "despachar", return_value="nada"), \
                mock.patch.object(bot_farm, "carregar_conf", return_value=b.conf), mock.patch.object(bot_farm.ESTADO_ARQ.__class__, "write_text"), \
                mock.patch.object(bot_farm, "iniciar", return_value="Maxima") as ini, mock.patch("time.sleep"):
            return b.passo(), ini

    def test_stamina_baixa_cacando_sai_e_treina(self):
        b = self.bot(cacando=True, na_cidade=False, stamina=0.2)
        self.passo(b)
        b.sair_da_cacada.assert_called_once()
        b.treinar.assert_called_once()

    def test_carga_alta_despacha_e_continua_cacando(self):
        b = self.bot(cacando=True, na_cidade=False, carga=0.9)
        espera, _ = self.passo(b)
        b.despachar_na_cacada.assert_called_once()
        b.treinar.assert_not_called()
        self.assertEqual(espera, 30)

    def test_bless_5_de_5_e_normal_e_caca_solo(self):
        b = self.bot(bless="5/5")
        _, ini = self.passo(b)
        ini.assert_called_once()
        self.assertEqual(ini.call_args[0][3], "FARM")
        self.assertIn("Iniciar caçada", ini.call_args[0][4])
        b.treinar.assert_not_called()

    def test_bless_faltando_treina_e_nao_caca(self):
        b = self.bot(bless="3/5")
        _, ini = self.passo(b)
        ini.assert_not_called()
        b.treinar.assert_called_once()

    def test_stamina_baixa_na_cidade_treina_ate_encher(self):
        b = self.bot(stamina=2.0, na_cidade=True)
        b.treinando = True
        _, ini = self.passo(b)
        ini.assert_not_called()
        b.treinar.assert_not_called()                  # já está treinando: só espera


class SeguirOKnight(unittest.TestCase):
    def test_segue_o_nome_do_knight_de_quem_usa(self):
        bot = hunt.Hunt(lambda linha: None)
        bot.abas = {c: mock.Mock(**{"js.return_value": ""}) for c in ("EK", "ED")}
        bot.tentar = lambda *a: None
        with mock.patch.object(hunt, "CHARS", ["EK", "ED"]), mock.patch.dict(hunt.NOMES, {"EK": "Fayre Knight"}):
            bot.alvos()
        self.assertIn('"Fayre Knight"', bot.abas["ED"].js.call_args[0][0])
        self.assertIn('"Mais pr', bot.abas["EK"].js.call_args[0][0])


class ListaDeCacadas(unittest.TestCase):
    def test_cartao_sem_figura_usa_a_do_monstro(self):
        jogo = {"A": {"monstros": ["Rat"], "figura": "curta"}, "B": {"monstros": ["Desconhecido"], "figura": ""}}
        lista, fichas = perfil.dados_da_lista(jogo, {"Rat": {"figura": "F" * 900, "vida": 1}})
        self.assertEqual(lista["A"]["figura"], "F" * 900)
        self.assertEqual(lista["B"]["figura"], "")
        self.assertEqual(list(fichas), ["Rat"])


if __name__ == "__main__":
    unittest.main()
