#!/usr/bin/env python3
"""Gera o produtos.json usado pelo buscador a partir do mata010.csv exportado do Protheus.

Só entram itens ATIVOS: "Blq. de Tela" = Não ou em branco. Itens bloqueados (Sim) ficam de fora,
para o buscador não sugerir cadastro inativo.

Uso:
    python gerar_base.py                       # lê mata010.csv e grava produtos.json (só ativos)
    python gerar_base.py outro.csv -o base.json
    python gerar_base.py --incluir-bloqueados  # inclui também os bloqueados

Formato de entrada (separador ";", cabeçalho obrigatório):
    Codigo;Descricao;Tipo;Unidade;Grupo;Pos.IPI/NCM;Blq. de Tela

Formato de saída: array JSON, um registro por linha:
    [codigo, descricao, tipo, unidade, grupo, ncm]
"""
import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

COLUNAS = ["Codigo", "Descricao", "Tipo", "Unidade", "Grupo", "Pos.IPI/NCM"]


def bloqueado(linha):
    return (linha.get("Blq. de Tela") or "").strip().lower() in ("sim", "s")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", nargs="?", default="mata010.csv", help="arquivo de entrada (padrão: mata010.csv)")
    ap.add_argument("-o", "--saida", default="produtos.json", help="arquivo de saída (padrão: produtos.json)")
    ap.add_argument("--encoding", default="latin-1", help="codificação do CSV (padrão: latin-1)")
    ap.add_argument("--incluir-bloqueados", action="store_true", help='inclui itens com "Blq. de Tela" = Sim')
    a = ap.parse_args()

    registros, ignorados = [], 0
    with open(a.csv, encoding=a.encoding, newline="") as f:
        leitor = csv.DictReader(f, delimiter=";")
        faltando = [c for c in COLUNAS if c not in (leitor.fieldnames or [])]
        if faltando:
            sys.exit("Colunas não encontradas no CSV: " + ", ".join(faltando))
        for linha in leitor:
            if bloqueado(linha) and not a.incluir_bloqueados:
                ignorados += 1
                continue
            reg = [(linha[c] or "").strip() for c in COLUNAS]
            if reg[0] and reg[1]:
                registros.append(reg)

    with open(a.saida, "w", encoding="utf-8") as f:
        f.write("[\n")
        f.write(",\n".join(json.dumps(r, ensure_ascii=False) for r in registros))
        f.write("\n]\n")

    info_path = Path(a.saida).resolve().with_name("produtos-info.json")
    info = {
        "gerado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
        "quantidade": len(registros),
    }
    with info_path.open("w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(f"{len(registros)} produtos ativos gravados em {a.saida} ({ignorados} bloqueados ignorados)")
    print(f"Metadados da base gravados em {info_path.name}")


if __name__ == "__main__":
    main()
