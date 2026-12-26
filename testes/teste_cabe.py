import contextlib, io, json, re, subprocess, sys, unittest
from pathlib import Path
RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import cabe


def roda(*a):
    s = io.StringIO()
    with contextlib.redirect_stdout(s):
        c = cabe.main(list(a))
    return c, s.getvalue()


class Dados(unittest.TestCase):
    def test_soma_bate_com_download_publicado(self):
        # totais publicados na tabela da Unsloth e nos arquivos da versão sem trava
        pub = {"UD-IQ1_S": 233.0, "UD-IQ1_M": 250.4, "UD-IQ2_XXS": 300.5, "UD-Q2_K_XL": 334.8, "UD-IQ3_XXS": 394.7,
               "UD-IQ3_S": 423.6, "UD-Q3_K_XL": 491.2, "UD-Q8_K_XL": 508.4, "sem-trava-128": 226.4, "sem-trava-256": 435.5, "sem-trava-512": 514.5}
        for v in cabe.dados()["versoes"]:
            self.assertAlmostEqual(v["pesos"] + v["tabela"], pub[v["id"]], delta=0.11)

    def test_maior_e_mais_fiel(self):
        f = [v["fidelidade"] for v in cabe.dados()["versoes"] if not v["sem_trava"]]
        self.assertEqual(f, sorted(f))


class Conta(unittest.TestCase):
    def test_pc_comum_nao_cabe(self):
        self.assertIsNone(cabe.melhor(cabe.conta(32, 1000)))

    def test_64_cabe_justo(self):
        m = cabe.melhor(cabe.conta(64, 1000))
        self.assertEqual((m["id"], m["veredito"]), ("UD-IQ1_S", "cabe justo"))

    def test_128_de_verdade_aparece_como_127(self):
        r = cabe.conta(126.7, 1000, sem_trava=True)
        self.assertEqual([x["veredito"] for x in r], ["cabe", "não cabe", "não cabe"])

    def test_disco_curto(self):
        self.assertEqual(cabe.conta(256, 100)[0]["veredito"], "falta disco")

    def test_memoria_grande_escolhe_o_original(self):
        self.assertEqual(cabe.melhor(cabe.conta(512, 2000))["id"], "UD-Q8_K_XL")

    def test_download(self):
        self.assertAlmostEqual(cabe.horas_download(233, 300), 1.726, places=2)

    def test_saida_sem_maquina_que_cabe(self):
        c, s = roda("cabe", "--ram", "16", "--ssd", "500")
        self.assertEqual(c, 1)
        self.assertIn("Nenhuma versão cabe", s)

    def test_so_falta_disco_nao_diz_que_nao_cabe(self):
        c, s = roda("cabe", "--ram", "128", "--ssd", "100")
        self.assertEqual(c, 1)
        self.assertIn("libere mais 133 GB para baixar a UD-IQ1_S", s)
        self.assertIn("libere mais 1 GB", roda("cabe", "--ram", "128", "--ssd", "232.99")[1])
        self.assertNotIn("Nenhuma versão cabe", s)


class Custo(unittest.TestCase):
    def test_precos(self):
        p = cabe.dados()["precos_usd_por_milhao"]
        self.assertAlmostEqual(cabe.custo_mes(50, 10, p["deepseek_pico"]), 27)
        self.assertAlmostEqual(cabe.custo_mes(50, 10, p["claude_opus_5_5"]), 400)

    def test_empate_contra_os_dois(self):
        s = roda("custo", "--entrada", "50", "--saida", "10", "--maquina", "4000", "--watts", "200", "--kwh", "0.17")[1]
        self.assertIn("empata em 212 meses", s)
        self.assertIn("empata em 10 meses", s)

    def test_nunca_se_paga(self):
        self.assertIsNone(cabe.meses_para_pagar(4000, 30, 27))
        self.assertAlmostEqual(cabe.meses_para_pagar(4000, 7, 27), 200)

    def test_negativo_recusado(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            roda("custo", "--entrada", "-1", "--saida", "1")


class Cartao(unittest.TestCase):
    BOM = "---\nlicense: mit\nbase_model: deepseek-ai/X\n---\n## Benchmarks run on Q8_0\n**Honest caveats**\nRaw results in evals/\n"

    def test_completo(self):
        a, sem = cabe.ler_cartao(self.BOM)
        self.assertTrue(all(x["achou"] for x in a))
        self.assertFalse(sem)

    def test_vazio_e_sem_trava(self):
        a, sem = cabe.ler_cartao("# Best model ever, uncensored")
        self.assertFalse(any(x["achou"] for x in a))
        self.assertTrue(sem)

    def test_origem_em_lista_e_frase_solta(self):
        a, _ = cabe.ler_cartao("---\nbase_model:\n- deepseek-ai/X\n---\naddressing key limitations from earlier versions.\n")
        d = {x["nome"]: x for x in a}
        self.assertEqual(d["origem"]["trecho"], "deepseek-ai/X")
        self.assertFalse(d["limites"]["achou"])

    def test_endereco_estranho(self):
        with self.assertRaises(SystemExit):
            roda("cartao", "https://exemplo.com/a/b/c")


class Recibo(unittest.TestCase):
    ARQ = str(RAIZ / "exemplo" / "recibo-ficticio.jsonl")

    def test_bate(self):
        c, s = roda("recibo", self.ARQ, "--diz", "8/10")
        self.assertEqual(c, 0)
        self.assertIn("BATE", s)
        self.assertIn("só 2 assunto", s)

    def test_nao_bate(self):
        self.assertEqual(roda("recibo", self.ARQ, "--diz", "10/10")[0], 1)

    def test_nao_confia_no_campo_correct(self):
        t, _ = cabe.recontar([json.dumps({"gold": "A", "pred": "B", "correct": True})])
        self.assertEqual(t, [0, 1])

    def test_linha_quebrada(self):
        with self.assertRaises(ValueError):
            cabe.recontar(["{"])


class Pagina(unittest.TestCase):
    HTML = (RAIZ / "calculadora" / "index.html").read_text(encoding="utf-8")

    def test_dados_da_pagina_sao_os_do_kit(self):
        m = re.search(r'<script id="dados" type="application/json">(.*?)</script>', self.HTML, re.S)
        self.assertEqual(json.loads(m.group(1)), cabe.dados())

    def test_mesmo_veredito(self):
        js = re.search(r"/\*CONTA\*/(.*?)/\*FIM\*/", self.HTML, re.S).group(1)
        casos = [(m, s) for m in (16, 62, 64, 92, 126.7, 200, 256, 512) for s in (100, 300, 1000)]
        prog = f"const D={json.dumps(cabe.dados())};{js};console.log(JSON.stringify({json.dumps(casos)}.map(([m,s])=>D.versoes.map(v=>avaliar(v,m,s).v))))"
        try:
            r = subprocess.run(["node", "-e", prog], capture_output=True, text=True, timeout=30)
        except FileNotFoundError:
            self.skipTest("sem node")
        self.assertEqual(r.returncode, 0, r.stderr)
        nomes = {"cabe": "cabe", "cabe justo": "justo", "não cabe": "nao", "falta disco": "disco"}
        esperado = [[nomes[cabe.avaliar(v, m, s)["veredito"]] for v in cabe.dados()["versoes"]] for m, s in casos]
        self.assertEqual(json.loads(r.stdout), esperado)


    def test_mesma_conta_de_empate(self):
        js = re.search(r"/\*CONTA\*/(.*?)/\*FIM\*/", self.HTML, re.S).group(1)
        casos = [(4000, 8.16, 27), (4000, 8.16, 400), (4000, 30, 27)]
        try:
            r = subprocess.run(["node", "-e", f"{js};console.log(JSON.stringify({json.dumps(casos)}.map(c=>empate(...c))))"], capture_output=True, text=True, timeout=30)
        except FileNotFoundError:
            self.skipTest("sem node")
        self.assertEqual(r.returncode, 0, r.stderr)
        for a, b in zip(json.loads(r.stdout), (cabe.meses_para_pagar(*c) for c in casos)):
            self.assertAlmostEqual(a, b) if b else self.assertIsNone(a)


if __name__ == "__main__":
    unittest.main()
