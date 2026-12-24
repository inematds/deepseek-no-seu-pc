# Playbook: DeepSeek no seu PC, da pasta vazia ao kit funcionando

**🇧🇷 [Português](PLAYBOOK.md) · 🇺🇸 [English](PLAYBOOK.en.md) · 🇪🇸 [Español](PLAYBOOK.es.md)**

O que você constrói: uma calculadora que diz se um modelo aberto cabe numa máquina, o que se perde e quanto custa. Serve para o DeepSeek 1214 e para o próximo modelo que sair.

## 1. A pasta

```
meu-kit/
├── dados/versoes.json      números publicados, com fonte e data
├── cabe.py                 os 4 comandos
├── atualizar.py            leva os dados para a página
├── calculadora/index.html  a mesma conta no navegador
├── exemplo/                resultado de teste fictício
└── testes/teste_cabe.py
```

```bash
mkdir -p meu-kit/{dados,calculadora,exemplo,testes} && cd meu-kit && git init
```

## 2. Os números, antes do código

Abra a página de quem publicou cada versão e anote, por arquivo:

| Campo | Onde achar |
|---|---|
| `pesos` | tamanho dos arquivos do modelo, em GB, sem a tabela de consulta |
| `tabela` | tamanho da tabela que fica no SSD (0 se o modelo não tem) |
| `minimo` | RAM + VRAM mínima publicada |
| `fidelidade` | concordância com o original, se publicada; senão `null` |

Regra: número sem fonte não entra. O que a página não diz fica `null` e aparece como "não publicado".

**Pedido para a sua IA:**

```
Leia a página <endereço do modelo> e monte dados/versoes.json com id, bits, pesos, tabela, minimo e fidelidade.
Some pesos + tabela e compare com o download publicado. Se algo não estiver na página, use null e me avise. Não estime.
```

## 3. A conta

```
memória < mínimo publicado           → não cabe
disco livre < pesos + tabela         → falta disco
memória ≥ pesos + 10 GB              → cabe
senão                                → cabe justo (parte dos pesos vem do SSD)
```

A sugestão é a versão mais fiel entre as que cabem inteiras; se nenhuma cabe, a que menos depende do SSD.

**Pedido:**

```
Escreva cabe.py só com a biblioteca padrão. Comando "cabe": lê a RAM (Linux e macOS), a placa NVIDIA e o disco livre,
aceita --ram, --vram e --ssd, aplica a regra do passo 3 e mostra o motivo de cada veredito. Não baixe nada.
```

## 4. Custo, página e recontagem

- `custo`: tokens por mês × preço oficial; com `--maquina`, os meses até empatar. Se a luz custa mais que a API, a resposta é "não se paga".
- `cartao`: procura na página licença, origem, arquivo testado, limites e resultado bruto. É busca por palavras: aponta onde olhar.
- `recibo`: reconta `gold` contra `pred` linha a linha, sem confiar no campo `correct`, e compara com `--diz`.

## 5. A página

Copie a função da conta para o JavaScript, entre `/*CONTA*/` e `/*FIM*/`, e deixe os dados num bloco JSON. `python3 atualizar.py` sincroniza os dois.

## 6. Testes

```bash
python3 -m unittest discover -s testes -p 'teste_*.py'
```

Casos que não podem faltar: 32 GB não cabe; 64 GB cabe justo; 128 GB que aparecem como 126,7; disco curto; soma igual ao download publicado; página e programa com o mesmo veredito em 24 máquinas.

## 7. Modelo novo

1. Edite `dados/versoes.json` (números e `conferido_em`).
2. Troque os totais do primeiro teste pelos publicados.
3. Rode `python3 atualizar.py` e os testes.
4. Releia os textos com número: guia, README e a nota da calculadora.

Não precisa de agendamento: rode quando sair versão nova.

```
página publicada → dados/versoes.json → cabe.py ─┐
                                    └→ atualizar.py → calculadora → decisão sua
```
