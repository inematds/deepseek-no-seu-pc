#!/usr/bin/env python3
"""DeepSeek no seu PC: cabe ou não cabe, o que se perde e quanto custa.

Só biblioteca padrão. Não baixa modelo, não carrega modelo e não chama IA.
O único comando que usa a internet é `cartao` com um endereço do Hugging Face (só leitura).
"""
import argparse, json, math, os, re, shutil, subprocess, sys, urllib.request
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RESERVA = 10  # GB que deixamos para o sistema e para a conversa (estimativa nossa)


def dados():
    return json.loads((AQUI / "dados" / "versoes.json").read_text(encoding="utf-8"))


def num(x, casas=1):
    return f"{x:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


# ---------- máquina ----------
def ler_ram():
    try:
        for linha in Path("/proc/meminfo").read_text().splitlines():
            if linha.startswith("MemTotal"):
                return int(linha.split()[1]) * 1024 / 1e9
    except OSError:
        pass
    try:
        return int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=10).stdout) / 1e9
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def ler_vram():
    """GB de placa NVIDIA. 0 quando não há placa ou quando a memória é a mesma da RAM (unificada)."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return 0.0
    return sum(int(x) * 1048576 / 1e9 for x in re.findall(r"^\s*(\d+)\s*$", r.stdout, re.M))


# ---------- conta ----------
def avaliar(v, memoria, ssd):
    baixar = v["pesos"] + v["tabela"]
    r = {"id": v["id"], "bits": v["bits"], "baixar": baixar, "fidelidade": v["fidelidade"], "sem_trava": v["sem_trava"],
         "do_ssd": 0.0}
    if memoria < v["minimo"] * 0.97:  # 128 GB vendidos aparecem como ~127 no sistema
        r["veredito"], r["motivo"] = "não cabe", f"pede {v['minimo']} GB de memória"
    elif ssd < baixar:
        r["veredito"], r["motivo"] = "falta disco", f"o download tem {num(baixar)} GB"
    elif memoria >= v["pesos"] + RESERVA:
        r["veredito"], r["motivo"] = "cabe", "o modelo inteiro fica na memória"
    else:
        r["do_ssd"] = v["pesos"] - max(memoria - RESERVA, 0)
        r["veredito"], r["motivo"] = "cabe justo", f"cerca de {num(r['do_ssd'], 0)} GB ficam indo e voltando do SSD: mais lento"
    return r


def conta(memoria, ssd, sem_trava=False):
    return [avaliar(v, memoria, ssd) for v in dados()["versoes"] if v["sem_trava"] == sem_trava]


def melhor(lista):
    """A mais fiel entre as que cabem inteiras; se nenhuma cabe inteira, a que menos depende do SSD."""
    cabe = [r for r in lista if r["veredito"] == "cabe"]
    if cabe:
        return max(cabe, key=lambda r: (r["fidelidade"] or 0, r["baixar"]))
    justo = [r for r in lista if r["veredito"] == "cabe justo"]
    return min(justo, key=lambda r: r["do_ssd"]) if justo else None


def falta_de_disco(lista):
    """A menor versão que a memória aguenta e que só não cabe por falta de espaço no disco."""
    return min((r for r in lista if r["veredito"] == "falta disco"), key=lambda r: r["baixar"], default=None)


def horas_download(gb, mbps):
    return gb * 8000 / mbps / 3600


def cmd_cabe(a):
    ram = a.ram if a.ram is not None else ler_ram()
    if ram is None:
        sys.exit("Não consegui ler a memória. Informe: --ram 128")
    vram = a.vram if a.vram is not None else (0.0 if a.ram is not None else ler_vram())
    ssd = a.ssd if a.ssd is not None else shutil.disk_usage(a.pasta).free / 1e9
    memoria = ram + vram
    print(f"Sua máquina: {num(ram, 0)} GB de memória + {num(vram, 0)} GB de placa = {num(memoria, 0)} GB · {num(ssd, 0)} GB livres no disco")
    lista = conta(memoria, ssd, a.sem_trava)
    print(f"\n{'versão':<15}{'tipo':<18}{'baixar':>9}  {'mesma palavra':>17}  veredito")
    for r in lista:
        fid = "não publicado" if r["fidelidade"] is None else num(r["fidelidade"]) + "%"
        print(f"{r['id']:<15}{r['bits']:<18}{num(r['baixar']):>6} GB  {fid:>17}  {r['veredito']}: {r['motivo']}")
    m = melhor(lista)
    print()
    if a.sem_trava:
        print("Exemplo de um publicador; há várias versões sem trava. Antes de baixar outra, leia a página dela: cabe.py cartao dono/modelo")
    if m:
        print(f"Sugestão: {m['id']} ({m['veredito']}). Download de {num(m['baixar'])} GB: "
              f"{num(horas_download(m['baixar'], a.mbps))} h numa internet de {a.mbps} Mbps.")
    elif falta_de_disco(lista):
        f = falta_de_disco(lista)
        print(f"A memória dá, o que falta é disco: libere mais {num(max(1, math.ceil(round(f['baixar'] - ssd, 6))), 0)} GB para baixar a {f['id']}.")
    else:
        print("Nenhuma versão cabe nesta máquina. Use pela API (veja `custo`) ou um modelo menor (veja o README).")
    print("\n\"Mesma palavra\": quantas vezes a versão menor escolhe a mesma próxima palavra que o modelo original (medido pela Unsloth).")
    print("Tamanhos e memória mínima: publicados por quem fez cada versão, lidos em 24/12/2026. "
          f"\"Cabe\" e \"cabe justo\": conta nossa, com {RESERVA} GB de folga. Não medimos a velocidade.")
    return 0 if m else 1


# ---------- custo ----------
def custo_mes(entrada, saida, preco):
    return entrada * preco["entrada"] + saida * preco["saida"]


def meses_para_pagar(maquina, luz_mes, api_mes):
    sobra = api_mes - luz_mes
    return None if sobra <= 0 else maquina / sobra


def cmd_custo(a):
    p = dados()["precos_usd_por_milhao"]
    print(f"Por mês: {num(a.entrada)} milhões de tokens de entrada e {num(a.saida)} milhões de saída (sem desconto de cache)")
    nomes = {"deepseek_fora_do_pico": "DeepSeek 1214, API oficial, fora do pico", "deepseek_pico": "DeepSeek 1214, API oficial, no pico",
             "claude_opus_5_5": "Claude Opus 5.5, API"}
    for k, nome in nomes.items():
        print(f"  {nome:<42} US$ {num(custo_mes(a.entrada, a.saida, p[k]), 2)}")
    if a.maquina:
        luz = a.watts / 1000 * a.horas * 30 * a.kwh
        print(f"\nMáquina de US$ {num(a.maquina, 0)} + luz de US$ {num(luz, 2)} por mês:")
        for nome, k in (("DeepSeek pela API, no pico", "deepseek_pico"), ("Claude Opus 5.5 pela API", "claude_opus_5_5")):
            m = meses_para_pagar(a.maquina, luz, custo_mes(a.entrada, a.saida, p[k]))
            print(f"  Contra o {nome}: " + ("a luz já custa mais que a API; não se paga por preço." if m is None else f"empata em {num(m, 0)} meses ({num(m / 12)} anos)."))
        print("  A versão que cabe em casa não tem a mesma qualidade do Claude, e a velocidade não foi medida.")
        print("  Ela pode valer por outro motivo: o texto não sai do seu computador.")
    print("\nPreços oficiais lidos em 24/12/2026. Confira antes de decidir: eles mudam.")
    return 0


# ---------- cartão ----------
PERGUNTAS = [
    ("licença", r"^license:\s*(\S+)", "A página diz a licença?"),
    ("origem", r"^base_model:[ \t]*(?:\n[ \t]*-[ \t]*)?(\S+)", "Diz de qual modelo oficial veio?"),
    ("arquivo testado", r"((?:evaluations?|benchmarks?|tests?|avalia|teste)[^\n]{0,200}(?:IQ\d|Q\d|FP8|BF16)[^\n]{0,60})", "Diz QUAL arquivo foi testado?"),
    ("limites", r"^(?:#+|\*\*|[-*] )[^\n]{0,60}?((?:caveats?|limitations?|limita[çc][õo]es|known issues)[^\n]{0,80})", "Conta os próprios limites?"),
    ("recibos", r"((?:evals?/|receipts?|raw (?:json|results)|transcripts?)[^\n]{0,80})", "Publica o resultado bruto dos testes?"),
]
SEM_TRAVA = r"uncensored|abliterated|obliterated|heretic|sem censura"


def ler_cartao(texto):
    achados = []
    for nome, padrao, pergunta in PERGUNTAS:
        m = re.search(padrao, texto, re.I | re.M)
        achados.append({"nome": nome, "pergunta": pergunta, "achou": bool(m), "trecho": re.sub(r"[*`|]", "", m.group(1)).strip()[:110] if m else ""})
    return achados, bool(re.search(SEM_TRAVA, texto, re.I))


def cmd_cartao(a):
    alvo = a.alvo
    if Path(alvo).is_file():
        texto = Path(alvo).read_text(encoding="utf-8", errors="replace")
    else:
        m = re.fullmatch(r"(?:https://huggingface\.co/)?([\w.-]+/[\w.-]+)/?", alvo)
        if not m:
            sys.exit("Informe um arquivo .md ou um endereço como dono/modelo do Hugging Face.")
        try:
            with urllib.request.urlopen(f"https://huggingface.co/{m.group(1)}/raw/main/README.md", timeout=30) as r:
                texto = r.read(2_000_000).decode("utf-8", "replace")
        except OSError as e:
            sys.exit(f"Não consegui abrir a página: {e}")
    achados, sem = ler_cartao(texto)
    for x in achados:
        print(f"[{'x' if x['achou'] else ' '}] {x['pergunta']}" + (f"\n      {x['trecho']}" if x["trecho"] else "\n      não achei: procure na página antes de baixar"))
    print("\nEsta página fala em versão SEM TRAVA: o modelo foi alterado para recusar menos. A responsabilidade do uso é sua." if sem else "\nNão achei sinal de versão sem trava.")
    print("Busca por palavras: ela mostra onde olhar, não garante que a afirmação é verdadeira.")
    return 0


# ---------- recibo ----------
def recontar(linhas):
    total, por = [0, 0], {}
    for n, l in enumerate(linhas, 1):
        if not l.strip():
            continue
        try:
            x = json.loads(l)
            certo = x["gold"] == x["pred"] if "gold" in x and "pred" in x else x["correct"]
        except (ValueError, KeyError, TypeError):
            raise ValueError(f"linha {n} não tem o formato esperado (gold e pred, ou correct)")
        s = por.setdefault(str(x.get("subject", "sem assunto")), [0, 0])
        for c in (total, s):
            c[0] += bool(certo)
            c[1] += 1
    return total, por


def cmd_recibo(a):
    try:
        total, por = recontar(Path(a.arquivo).read_text(encoding="utf-8").splitlines())
    except (OSError, ValueError) as e:
        sys.exit(f"Não consegui recontar: {e}")
    if not total[1]:
        sys.exit("Arquivo vazio.")
    for s, (c, t) in sorted(por.items()):
        print(f"  {s:<24} {c}/{t}  {num(100 * c / t)}%")
    print(f"  {'TOTAL':<24} {total[0]}/{total[1]}  {num(100 * total[0] / total[1])}%")
    if len(por) < 5:
        print(f"Atenção: só {len(por)} assunto(s). É pouco para dizer que o modelo é bom em tudo.")
    if a.diz:
        m = re.fullmatch(r"(\d+)/(\d+)", a.diz)
        if not m:
            sys.exit("Use --diz no formato 143/200")
        ok = [int(m.group(1)), int(m.group(2))] == total
        print("BATE com o que a página diz." if ok else f"NÃO BATE: a página diz {a.diz}.")
        return 0 if ok else 1
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description="DeepSeek no seu PC: cabe ou não cabe, o que se perde e quanto custa.")
    s = p.add_subparsers(dest="cmd", required=True)
    c = s.add_parser("cabe", help="diz qual versão cabe na sua máquina")
    c.add_argument("--ram", type=float, help="GB de memória (sem isto, lê a máquina)")
    c.add_argument("--vram", type=float, help="GB da placa de vídeo; em memória unificada use 0")
    c.add_argument("--ssd", type=float, help="GB livres no disco")
    c.add_argument("--pasta", default=".", help="pasta do disco que vai receber o modelo")
    c.add_argument("--mbps", type=float, default=300, help="velocidade da internet (padrão 300)")
    c.add_argument("--sem-trava", action="store_true", help="mostra as versões sem trava")
    c.set_defaults(f=cmd_cabe)
    c = s.add_parser("custo", help="compara API, Claude e máquina própria")
    c.add_argument("--entrada", type=float, required=True, help="milhões de tokens de entrada por mês")
    c.add_argument("--saida", type=float, required=True, help="milhões de tokens de saída por mês")
    c.add_argument("--maquina", type=float, help="preço da máquina em US$")
    c.add_argument("--watts", type=float, default=200)
    c.add_argument("--horas", type=float, default=8, help="horas ligada por dia")
    c.add_argument("--kwh", type=float, default=0.17, help="US$ por kWh (exemplo; ponha o seu)")
    c.set_defaults(f=cmd_custo)
    c = s.add_parser("cartao", help="lê a página de um modelo e mostra o que ela não conta")
    c.add_argument("alvo", help="arquivo .md ou dono/modelo")
    c.set_defaults(f=cmd_cartao)
    c = s.add_parser("recibo", help="reconta o resultado bruto de um teste (.jsonl)")
    c.add_argument("arquivo")
    c.add_argument("--diz", help="o que a página afirma, ex.: 143/200")
    c.set_defaults(f=cmd_recibo)
    a = p.parse_args(argv)
    for k in ("ram", "vram", "ssd", "entrada", "saida", "maquina", "watts", "horas", "kwh"):
        v = getattr(a, k, None)
        if v is not None and v < 0:
            p.error(f"--{k} não pode ser negativo")
    if getattr(a, "mbps", 1) <= 0:
        p.error("--mbps tem de ser maior que zero")
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
