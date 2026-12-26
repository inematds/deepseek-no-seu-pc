# Playbook: DeepSeek on your PC, from an empty folder to a working kit

**🇧🇷 [Português](PLAYBOOK.md) · 🇺🇸 [English](PLAYBOOK.en.md) · 🇪🇸 [Español](PLAYBOOK.es.md)**

What you build: a calculator that tells you whether an open model fits on a machine, what you lose, and how much it costs. It works for DeepSeek 1214 and for the next model that comes out.

## 1. The folder

```
meu-kit/
├── dados/versoes.json      published numbers, with source and date
├── cabe.py                 the 4 commands
├── atualizar.py            carries the data into the page
├── calculadora/index.html  the same calculation in the browser
├── exemplo/                fictitious test result
└── testes/teste_cabe.py
```

```bash
mkdir -p meu-kit/{dados,calculadora,exemplo,testes} && cd meu-kit && git init
```

## 2. The numbers, before the code

Open the page of whoever published each version and write down, per file:

| Field | Where to find it |
|---|---|
| `pesos` | size of the model files, in GB, without the lookup table |
| `tabela` | size of the table that stays on the SSD (0 if the model has none) |
| `minimo` | minimum published RAM + VRAM |
| `fidelidade` | agreement with the original, if published; otherwise `null` |

Rule: a number without a source doesn't go in. Whatever the page doesn't say stays `null` and shows up as "not published".

**Prompt for your AI:**

```
Read the page <model address> and build dados/versoes.json with id, bits, pesos, tabela, minimo and fidelidade.
Add pesos + tabela and compare with the published download. If something isn't on the page, use null and let me know. Don't estimate.
```

## 3. The calculation

```
memory < published minimum           → doesn't fit
free disk < pesos + tabela           → not enough disk
memory ≥ pesos + 10 GB               → fits
otherwise                            → tight fit (part of the weights comes from the SSD)
```

The suggestion is the most faithful version among those that fit entirely; if none fits, the one that depends least on the SSD.

**Prompt:**

```
Write cabe.py using only the standard library. Command "cabe": reads the RAM (Linux and macOS), the NVIDIA card and the free disk,
accepts --ram, --vram and --ssd, applies the rule from step 3 and shows the reason for each verdict. Don't download anything.
```

> Note: the program's responses (verdicts and messages from all four commands) come out in Portuguese.

## 4. Cost, page and recount

- `custo`: tokens per month × official price; with `--maquina`, the months until you break even. If electricity costs more than the API, the answer is "doesn't pay for itself".
- `cartao`: searches the page for license, origin, tested file, limits and raw result. It's a keyword search: it points to where to look.
- `recibo`: recounts `gold` against `pred` line by line, without trusting the `correct` field, and compares with `--diz`.

## 5. The page

Copy the calculation function into the JavaScript, between `/*CONTA*/` and `/*FIM*/`, and leave the data in a JSON block. `python3 atualizar.py` syncs the two.

## 6. Tests

```bash
python3 -m unittest discover -s testes -p 'teste_*.py'
```

Cases that can't be missing: 32 GB doesn't fit; 64 GB is a tight fit; 128 GB that show up as 126.7; not enough disk space; sum equal to the published download; page and program with the same verdict on 24 machines.

## 7. New model

1. Edit `dados/versoes.json` (numbers and `conferido_em`).
2. Replace the totals in the first test with the published ones.
3. Run `python3 atualizar.py` and the tests.
4. Reread the texts that contain numbers: guide, README and the calculator's note.

No scheduling needed: run it when a new version comes out.

```
published page → dados/versoes.json → cabe.py ─┐
                                  └→ atualizar.py → calculator → your decision
```
