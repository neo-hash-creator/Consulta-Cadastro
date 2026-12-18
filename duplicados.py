#!/usr/bin/env python3
"""Varredura de cadastros duplicados no mata010 (somente itens ativos).

Gera uma planilha com:
  - Resumo:     parâmetros e totais
  - Identicas:  grupos de itens com a mesma descrição (ignorando acentos, pontuação e caixa)
  - Similares:  pares de itens com similaridade >= mínimo (mesma lógica de pesos do buscador)

Uso:
    python duplicados.py                          # lê mata010.csv, grava relatorio-duplicados.xlsx
    python duplicados.py --minimo 0.8             # exige similaridade maior
    python duplicados.py -o relatorio.xlsx --incluir-bloqueados

Ativo = "Blq. de Tela" diferente de Sim (em branco conta como ativo).
Requer openpyxl para .xlsx; sem ele, grava um CSV por aba.
"""
import argparse
import collections
import csv
import itertools
import math
import re
import sys
import unicodedata

STOP = set("DE DO DA DOS DAS PARA P C COM E EM A O PC PCS UN FAG SKF TIMKEN NSK NTN KOYO INA NACHI".split())
COLUNAS = ["Codigo", "Descricao", "Tipo", "Unidade", "Grupo", "Pos.IPI/NCM"]

# Palavras que identificam variações do mesmo produto (cor, tamanho, lado, macho/fêmea...).
# Dois itens com conjuntos diferentes dessas palavras NÃO são duplicados (ex.: FUSIVEL MEDIO x FUSIVEL MINI).
# Mantenha igual ao ATRIB do index.html.
ATRIB = {}
for _canon, _vars in {
    "AMARELO": "AMARELA AMAR", "AZUL": "", "BRANCO": "BRANCA BCO BRC BRANC", "PRETO": "PRETA PRET PRT", "CINZA": "CINZ", "VERDE": "VERD",
    "VERMELHO": "VERMELHA VERM VRM VERMEL", "LARANJA": "LARAN", "MARROM": "MARR", "ROSA": "", "ROXO": "", "PRATA": "", "DOURADO": "",
    "INCOLOR": "", "TRANSPARENTE": "", "MINI": "", "MICRO": "", "MEDIO": "MEDIA MED", "MAXI": "", "GRANDE": "GDE",
    "PEQUENO": "PEQUENA PEQ", "CURTO": "CURTA", "LONGO": "LONGA", "DIREITO": "DIREITA DIR LD", "ESQUERDO": "ESQUERDA ESQ LE",
    "MACHO": "", "FEMEA": "", "SUPERIOR": "", "INFERIOR": "", "DIANTEIRO": "DIANTEIRA", "TRASEIRO": "TRASEIRA",
}.items():
    ATRIB[_canon] = _canon
    for _v in _vars.split():
        ATRIB[_v] = _canon


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").upper()


def chave(s):
    """Descrição normalizada para detectar idênticas."""
    return re.sub(r"[^A-Z0-9]+", " ", sem_acento(s)).strip()


def prep(s):
    s = sem_acento(s)
    s = re.sub(r"\bM(?=\d+\s*[X*])", "", s)          # M16X70 -> 16X70
    s = re.sub(r"(\d)\s*[X*]\s*(\d)", r"\1X\2", s)   # 16 x 70 -> 16X70
    s = re.sub(r"(\d)\.(\d+/\d+)", r"\1 \2", s)     # 1.1/2 -> 1 1/2
    s = re.sub(r"\b(\d{1,2})[.,](\d{1,2})\b", r"\1P\2", s)  # 8.8 -> 8P8
    return re.sub(r"[^A-Z0-9]+", " ", s).strip()


def tokens(s):
    out = set()
    for w in prep(s).split():
        out.add(w)
        m = re.match(r"^(\d+X\d+(?:X\d+)?)[A-Z]+$", w) or re.match(r"^(\d{3,6})[A-Z]", w)
        if m:
            out.add(m.group(1))
    return out


def tem_digito(w):
    return any(c.isdigit() for c in w)


def eh_ref(w):
    """Código de referência: letras e números juntos (ex.: RE546336, AN205474); exclui medidas (12X50, 220V, 20MM)."""
    return (len(w) >= 5 and w.isalnum() and tem_digito(w) and any(c.isalpha() for c in w)
            and not re.match(r"^\d+(X\d+)+[A-Z]*$", w) and not re.match(r"^\d+[A-Z]{1,3}$", w))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", nargs="?", default="mata010.csv")
    ap.add_argument("-o", "--saida", default="relatorio-duplicados.xlsx")
    ap.add_argument("--encoding", default="latin-1")
    ap.add_argument("--minimo", type=float, default=0.85,
                    help="abaixo disso os itens são considerados diferentes e não entram no relatório (padrão 0.85)")
    ap.add_argument("--duplicado", type=float, default=0.90,
                    help="a partir daqui o par é classificado como Duplicado; entre --minimo e este valor, Avaliar (padrão 0.90)")
    ap.add_argument("--incluir-bloqueados", action="store_true")
    ap.add_argument("--livre", action="store_true",
                    help="desliga as regras estritas (números, letras soltas e primeira palavra iguais); traz mais pares, com mais falsos positivos")
    ap.add_argument("--max-freq", type=int, default=300,
                    help="ignora, na busca de candidatos, palavras presentes em mais itens que isso (padrão 300)")
    a = ap.parse_args()

    itens = []
    with open(a.csv, encoding=a.encoding, newline="") as f:
        leitor = csv.DictReader(f, delimiter=";")
        faltando = [c for c in COLUNAS if c not in (leitor.fieldnames or [])]
        if faltando:
            sys.exit("Colunas não encontradas no CSV: " + ", ".join(faltando))
        for linha in leitor:
            blq = (linha.get("Blq. de Tela") or "").strip().lower() in ("sim", "s")
            if blq and not a.incluir_bloqueados:
                continue
            reg = [(linha[c] or "").strip() for c in COLUNAS]
            if reg[0] and reg[1]:
                itens.append(reg)
    n = len(itens)
    print(f"{n} itens ativos lidos")

    # --- idênticas
    grupos = collections.defaultdict(list)
    for i, r in enumerate(itens):
        grupos[chave(r[1])].append(i)
    identicas = [v for v in grupos.values() if len(v) > 1]
    em_identica = {}
    for gi, v in enumerate(identicas):
        for i in v:
            em_identica[i] = gi

    # --- similares
    T = [tokens(r[1]) for r in itens]
    DF = collections.Counter(w for t in T for w in t)
    peso = {w: (math.log(n / c)) * (1.5 if tem_digito(w) else 1) for w, c in DF.items()}
    Q = [[w for w in t if w not in STOP] for t in T]
    SQ = [sum(peso[w] for w in q) for q in Q]
    SP = [sum(peso[w] for w in t) for t in T]
    RARE = [[w for w in q if tem_digito(w) and len(w) >= 4 and DF[w] <= 10] for q in Q]
    REFS = [frozenset(w for w in q if eh_ref(w) and DF[w] <= 10) for q in Q]

    post = collections.defaultdict(list)
    for i, q in enumerate(Q):
        for w in q:
            if DF[w] <= a.max_freq:
                post[w].append(i)
    cand = set()
    for lst in post.values():
        for x, y in itertools.combinations(lst, 2):
            cand.add((x, y))
    print(f"{len(cand)} pares candidatos")

    def dir_score(i, j):
        if not Q[i] or SQ[i] <= 0:
            return 0.0
        if RARE[i] and not any(w in T[j] for w in RARE[i]):
            return 0.0
        hit = sum(peso[w] for w in Q[i] if w in T[j])
        if not hit:
            return 0.0
        return 0.8 * hit / SQ[i] + 0.2 * hit / SP[j]

    # Regras estritas (evitam pares que só parecem iguais): mesmos números/medidas,
    # mesmas letras soltas (ex.: TIPO A x TIPO C) e mesma primeira palavra (ex.: PARAFUSO x PORCA).
    NUM = [tuple(sorted(re.findall(r"\d+", sem_acento(r[1])))) for r in itens]
    LET = [frozenset(w for w in prep(r[1]).split() if len(w) == 1 and w.isalpha() and w != "P") for r in itens]
    PRIM = [(prep(r[1]).split() or [""])[0] for r in itens]
    ATR = [frozenset(ATRIB[w] for w in prep(r[1]).split() if w in ATRIB) for r in itens]

    def estrito(i, j):
        return NUM[i] == NUM[j] and LET[i] == LET[j] and PRIM[i] == PRIM[j] and ATR[i] == ATR[j]

    pares = []
    for i, j in cand:
        if i in em_identica and em_identica.get(j) == em_identica[i]:
            continue
        if not a.livre and not estrito(i, j):
            continue
        s1, s2 = dir_score(i, j), dir_score(j, i)
        s = (s1 + s2) / 2 if s1 and s2 else 0.0  # média dos dois sentidos
        comuns = sorted(REFS[i] & REFS[j])
        if comuns and s >= 0.5:
            # mesmo código de referência (ex.: RE546336) e o resto não conflita: é o mesmo item
            pares.append((max(s, 0.95), i, j, "Mesmo código de referência: " + ", ".join(comuns)))
        elif s >= a.minimo:
            pares.append((s, i, j, "Descrição similar"))
    pares.sort(key=lambda x: (-x[0], itens[x[1]][0]))
    print(f"{len(identicas)} grupos idênticos ({sum(len(v) for v in identicas)} itens); {len(pares)} pares similares")

    cab_item = ["Código", "Descrição", "Tipo", "UN", "Grupo", "NCM"]
    linhas_id = []
    for gi, v in enumerate(sorted(identicas, key=lambda v: itens[v[0]][0]), 1):
        for i in sorted(v, key=lambda i: itens[i][0]):
            linhas_id.append([gi] + itens[i])
    linhas_sim = []
    for s, i, j, motivo in pares:
        a_, b_ = itens[i], itens[j]
        if a_[0] > b_[0]:
            a_, b_ = b_, a_
        linhas_sim.append(["Duplicado" if s >= a.duplicado else "Avaliar", round(s, 3), motivo, *a_, *b_,
                           "Sim" if a_[5] == b_[5] else "Não"])
    n_dup = sum(1 for l in linhas_sim if l[0] == "Duplicado")
    cab_id = ["Grupo"] + cab_item
    cab_sim = ["Classificação", "Similaridade", "Motivo"] + [c + " A" for c in cab_item] + [c + " B" for c in cab_item] + ["Mesmo NCM"]
    resumo = [
        ["Itens ativos analisados", n],
        ["Duplicado (similaridade a partir de)", a.duplicado],
        ["Avaliar (similaridade a partir de)", a.minimo],
        ["Abaixo disso", "considerados itens diferentes (não listados)"],
        ["Grupos de descrição idêntica", len(identicas)],
        ["Itens nesses grupos", sum(len(v) for v in identicas)],
        ["Pares classificados como Duplicado", n_dup],
        ["Pares classificados como Avaliar", len(pares) - n_dup],
        ["Código de referência", "Dois itens com o mesmo código de referência (letras+números, ex.: RE546336) e sem conflito de medidas, lado, cor ou tamanho são tratados como Duplicado, mesmo com descrições um pouco diferentes."],
        ["Critério", "Ativo = Blq. de Tela diferente de Sim (em branco conta como ativo). Similaridade = média dos dois sentidos, com pesos por raridade de palavra, ignorando marcas."],
        ["Regras estritas", "desligadas (--livre)" if a.livre else
         "Os dois itens precisam ter os mesmos números/medidas (ex.: 1/2 x 3/4 não casa), as mesmas letras soltas (ex.: TIPO A x TIPO C), a mesma primeira palavra (ex.: PARAFUSO x PORCA) e os mesmos identificadores de cor, tamanho, lado ou macho/fêmea (ex.: FUSIVEL MEDIO x FUSIVEL MINI não casa)."],
    ]

    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError:
        base = a.saida.rsplit(".", 1)[0]
        for nome, cab, linhas in (("identicas", cab_id, linhas_id), ("similares", cab_sim, linhas_sim)):
            with open(f"{base}-{nome}.csv", "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(cab)
                w.writerows(linhas)
        print("openpyxl não instalado: gravei CSVs")
        return

    wb = Workbook()
    fonte, negrito = Font(name="Arial", size=10), Font(name="Arial", size=10, bold=True)
    fill = PatternFill("solid", start_color="D9E1F2")

    def aba(ws, cab, linhas, larg):
        ws.append(cab)
        for l in linhas:
            ws.append(l)
        for c in ws[1]:
            c.font, c.fill = negrito, fill
            c.alignment = Alignment(vertical="center", wrap_text=True)
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.font = fonte
        for k, wd in enumerate(larg, 1):
            ws.column_dimensions[get_column_letter(k)].width = wd
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions

    ws = wb.active
    ws.title = "Resumo"
    for l in resumo:
        ws.append(l)
    for row in ws.iter_rows():
        row[0].font = negrito
        for c in row[1:]:
            c.font = fonte
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["A"].width = 40
    ws.column_dimensions["B"].width = 90
    aba(wb.create_sheet("Identicas"), cab_id, linhas_id, [8, 10, 50, 7, 6, 8, 14])
    ws2 = wb.create_sheet("Similares")
    aba(ws2, cab_sim, linhas_sim, [13, 12, 34, 10, 44, 7, 6, 8, 14, 10, 44, 7, 6, 8, 14, 11])
    for row in ws2.iter_rows(min_row=2, min_col=2, max_col=2):
        row[0].number_format = "0.0%"
    wb.save(a.saida)
    print("Relatório gravado em", a.saida)


if __name__ == "__main__":
    main()
