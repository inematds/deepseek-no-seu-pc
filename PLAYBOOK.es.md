# Playbook: DeepSeek en tu PC, de la carpeta vacía al kit funcionando

**🇧🇷 [Português](PLAYBOOK.md) · 🇺🇸 [English](PLAYBOOK.en.md) · 🇪🇸 [Español](PLAYBOOK.es.md)**

Lo que construyes: una calculadora que dice si un modelo abierto cabe en una máquina, qué se pierde y cuánto cuesta. Sirve para el DeepSeek 1214 y para el próximo modelo que salga.

## 1. La carpeta

```
meu-kit/
├── dados/versoes.json      números publicados, con fuente y fecha
├── cabe.py                 los 4 comandos
├── atualizar.py            lleva los datos a la página
├── calculadora/index.html  la misma cuenta en el navegador
├── exemplo/                resultado de prueba ficticio
└── testes/teste_cabe.py
```

```bash
mkdir -p meu-kit/{dados,calculadora,exemplo,testes} && cd meu-kit && git init
```

## 2. Los números, antes del código

Abre la página de quien publicó cada versión y anota, por archivo:

| Campo | Dónde encontrarlo |
|---|---|
| `pesos` | tamaño de los archivos del modelo, en GB, sin la tabla de consulta |
| `tabela` | tamaño de la tabla que queda en el SSD (0 si el modelo no tiene) |
| `minimo` | RAM + VRAM mínima publicada |
| `fidelidade` | concordancia con el original, si está publicada; si no, `null` |

Regla: número sin fuente no entra. Lo que la página no dice queda como `null` y aparece como "no publicado".

**Pedido para tu IA:**

```
Lee la página <dirección del modelo> y arma dados/versoes.json con id, bits, pesos, tabela, minimo y fidelidade.
Suma pesos + tabela y compara con la descarga publicada. Si algo no está en la página, usa null y avísame. No estimes.
```

## 3. La cuenta

```
memoria < mínimo publicado           → no cabe
disco libre < pesos + tabla          → falta disco
memoria ≥ pesos + 10 GB              → cabe
si no                                → cabe justo (parte de los pesos viene del SSD)
```

La sugerencia es la versión más fiel entre las que caben enteras; si ninguna cabe, la que menos depende del SSD.

**Pedido:**

```
Escribe cabe.py solo con la biblioteca estándar. Comando "cabe": lee la RAM (Linux y macOS), la tarjeta NVIDIA y el disco libre,
acepta --ram, --vram y --ssd, aplica la regla del paso 3 y muestra el motivo de cada veredicto. No descargues nada.
```

> Nota: las respuestas del programa salen en portugués.

## 4. Costo, página y reconteo

- `custo`: tokens por mes × precio oficial; con `--maquina`, los meses hasta empatar. Si la electricidad cuesta más que la API, la respuesta es "no se paga".
- `cartao`: busca en la página licencia, origen, archivo probado, límites y resultado bruto. Es una búsqueda por palabras: señala dónde mirar.
- `recibo`: recuenta `gold` contra `pred` línea por línea, sin confiar en el campo `correct`, y compara con `--diz`.

## 5. La página

Copia la función de la cuenta al JavaScript, entre `/*CONTA*/` y `/*FIM*/`, y deja los datos en un bloque JSON. `python3 atualizar.py` sincroniza los dos.

## 6. Pruebas

```bash
python3 -m unittest discover -s testes -p 'teste_*.py'
```

Casos que no pueden faltar: 32 GB no cabe; 64 GB cabe justo; 128 GB que aparecen como 126.7; disco corto; suma igual a la descarga publicada; página y programa con el mismo veredicto en 24 máquinas.

## 7. Modelo nuevo

1. Edita `dados/versoes.json` (números y `conferido_em`).
2. Cambia los totales de la primera prueba por los publicados.
3. Ejecuta `python3 atualizar.py` y las pruebas.
4. Relee los textos con números: guía, README y la nota de la calculadora.

No hace falta programar una tarea: ejecútalo cuando salga una versión nueva.

```
página publicada → dados/versoes.json → cabe.py ─┐
                                    └→ atualizar.py → calculadora → decisión tuya
```
