#!/usr/bin/env python3
"""Lê os arquivos .out dos jobs (pasta saidas/) e gera:

  execucoes.csv  - uma linha por execução (config, repetição, job, tempos)
  processos.csv  - uma linha por processo por execução (tempo de cálculo de cada rank)
  resumo.csv     - uma linha por configuração (mediana/mín/máx, speedup, eficiência)
  resumo.md      - a mesma tabela em Markdown, para o relatório
  speedup.png, eficiencia.png, fases-rede.png, fases-processos.png, calculo-por-processo.png

Nenhum número é inventado: tudo sai dos arquivos .out. Uso:
  python3 analisa.py [pasta_das_saidas] [pasta_de_destino]
(padrão: ../saidas e a pasta deste script). Requer matplotlib.
"""
import csv
import glob
import os
import re
import statistics as st
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
SAIDAS = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, "..", "saidas")
DEST = sys.argv[2] if len(sys.argv) > 2 else AQUI

ESCALABILIDADE = ["1x2", "1x4", "1x6", "1x8", "2x8", "4x8"]
REDE = ["1x8", "2x4", "4x2"]
PROC_NUCLEO = ["1x8", "1x16", "1x32"]
FASES = ["geracao", "distribuicao", "calculo", "coleta"]
NOMES_FASES = {"geracao": "Geração", "distribuicao": "Distribuição",
               "calculo": "Cálculo", "coleta": "Coleta"}

RE_TEMPO = {
    "geracao": re.compile(r"Tempo de geração:\s+([\d.]+) s"),
    "distribuicao": re.compile(r"Tempo de distribuição:\s+([\d.]+) s"),
    "calculo": re.compile(r"Tempo de cálculo:\s+([\d.]+) s"),
    "multiplicacao": re.compile(r"Tempo de multiplicação:\s+([\d.]+) s"),
    "coleta": re.compile(r"Tempo de coleta:\s+([\d.]+) s"),
    "total": re.compile(r"Tempo total:\s+([\d.]+) s"),
}
RE_PROC = re.compile(r"rank (\d+): ([\d.]+) s")
RE_CHECK = re.compile(r"Checksum\s+=\s+(\S+)")


def le_saidas():
    execs, procs = [], []
    for caminho in sorted(glob.glob(os.path.join(SAIDAS, "*.out"))):
        nome = os.path.basename(caminho)
        m = re.match(r"(sequencial|p(\d+)x(\d+))\.(\d+)\.out$", nome)
        if not m:
            continue  # hello, teste etc. não são medições
        if m.group(1) == "sequencial":
            config, nos, ppn = "seq", 1, 1
        else:
            nos, ppn = int(m.group(2)), int(m.group(3))
            config = f"{nos}x{ppn}"
        job = m.group(4)
        texto = open(caminho, encoding="utf-8", errors="replace").read()
        blocos = re.split(r"^== Repetição (\d+)\s*$", texto, flags=re.M)
        # blocos = [cabeçalho, rep1, texto1, rep2, texto2, ...]
        for i in range(1, len(blocos) - 1, 2):
            rep, b = int(blocos[i]), blocos[i + 1]
            linha = {"config": config, "nos": nos, "ppn": ppn, "processos": nos * ppn,
                     "repeticao": rep, "job": job, "arquivo": nome}
            for k, rx in RE_TEMPO.items():
                mm = rx.search(b)
                linha[k] = float(mm.group(1)) if mm else ""
            if config == "seq":
                linha["calculo"] = linha["multiplicacao"]
            del linha["multiplicacao"]
            mm = RE_CHECK.search(b)
            linha["checksum"] = mm.group(1) if mm else ""
            calcs = []
            for p in RE_PROC.finditer(b):
                calcs.append(float(p.group(2)))
                procs.append({"config": config, "repeticao": rep, "job": job,
                              "rank": int(p.group(1)),
                              "calculo": float(p.group(2))})
            linha["calc_proc_min"] = min(calcs) if calcs else ""
            linha["calc_proc_max"] = max(calcs) if calcs else ""
            if linha["total"] == "":
                print(f"aviso: {nome} repetição {rep} sem tempo total (incompleta?)")
                continue
            execs.append(linha)
    return execs, procs


def grava_csv(caminho, linhas):
    if not linhas:
        return
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0].keys()))
        w.writeheader()
        w.writerows(linhas)


def mediana(execs, config, campo):
    v = [e[campo] for e in execs if e["config"] == config and e[campo] != ""]
    return st.median(v) if v else None


def main():
    execs, procs = le_saidas()
    if not execs:
        sys.exit(f"nenhuma saída de medição encontrada em {SAIDAS}")
    grava_csv(os.path.join(DEST, "execucoes.csv"), execs)
    grava_csv(os.path.join(DEST, "processos.csv"), procs)

    configs = sorted({e["config"] for e in execs},
                     key=lambda c: (0, 0, 0) if c == "seq" else
                     (1, int(c.split("x")[0]) * int(c.split("x")[1]), int(c.split("x")[0])))
    checks = {e["checksum"] for e in execs}
    if len(checks) > 1:
        print("ATENÇÃO: checksums diferentes entre execuções:", checks)

    if "seq" not in configs:
        sys.exit("falta a saída da versão sequencial (referência)")
    t_seq = mediana(execs, "seq", "total")
    f_seq = mediana(execs, "seq", "geracao") / t_seq
    print(f"Sequencial: mediana {t_seq:.3f} s; fração sequencial f = {f_seq:.4f}; "
          f"teto de Amdahl 1/f = {1 / f_seq:.2f}")

    resumo = []
    for c in configs:
        tot = [e["total"] for e in execs if e["config"] == c]
        e0 = next(e for e in execs if e["config"] == c)
        med = st.median(tot)
        p = e0["processos"]
        s = t_seq / med
        linha = {"config": c, "nos": e0["nos"], "processos": p, "repeticoes": len(tot),
                 "total_mediana": round(med, 3), "total_min": round(min(tot), 3),
                 "total_max": round(max(tot), 3), "speedup": round(s, 3),
                 "eficiencia": round(s / p, 3),
                 "amdahl": round(1 / (f_seq + (1 - f_seq) / p), 3)}
        for fz in FASES:
            m = mediana(execs, c, fz)
            linha[fz + "_mediana"] = round(m, 3) if m is not None else ""
        resumo.append(linha)
    grava_csv(os.path.join(DEST, "resumo.csv"), resumo)

    with open(os.path.join(DEST, "resumo.md"), "w", encoding="utf-8") as f:
        f.write(f"Fração sequencial medida f = {f_seq:.4f} "
                f"(geração / total na versão sequencial); teto 1/f = {1 / f_seq:.2f}\n\n")
        f.write("| Config | Nós | Proc. | Rep. | Mediana (s) | Mín (s) | Máx (s) | Speedup | Eficiência | Teto Amdahl |\n")
        f.write("|---|---|---|---|---|---|---|---|---|---|\n")
        for r in resumo:
            nome = "sequencial" if r["config"] == "seq" else r["config"]
            f.write(f"| {nome} | {r['nos']} | {r['processos']} | {r['repeticoes']} | "
                    f"{r['total_mediana']:.3f} | {r['total_min']:.3f} | {r['total_max']:.3f} | "
                    f"{r['speedup']:.2f} | {r['eficiencia']:.2f} | {r['amdahl']:.2f} |\n")
        f.write("\nMediana do tempo por fase (s):\n\n| Config | Geração | Distribuição | Cálculo | Coleta |\n|---|---|---|---|---|\n")
        for r in resumo:
            f.write(f"| {r['config']} | " + " | ".join(str(r[fz + '_mediana']) for fz in FASES) + " |\n")
        f.write("\nDesequilíbrio do cálculo (medianas por configuração, tempo de cálculo de cada processo):\n\n"
                "| Config | Mín. proc (s) | Máx. proc (s) | Máx/Mín |\n|---|---|---|---|\n")
        for c in configs:
            if c == "seq":
                continue
            mi, ma = mediana(execs, c, "calc_proc_min"), mediana(execs, c, "calc_proc_max")
            if mi:
                f.write(f"| {c} | {mi:.3f} | {ma:.3f} | {ma / mi:.2f} |\n")
    print(open(os.path.join(DEST, "resumo.md"), encoding="utf-8").read())

    graficos(execs, procs, resumo, f_seq)


def graficos(execs, procs, resumo, f_seq):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib não instalado: CSVs gerados, gráficos não (pip install --user matplotlib)")
        return
    r = {x["config"]: x for x in resumo}
    esc = [c for c in ESCALABILIDADE if c in r]

    # Speedup (log-log) com ideal e teto de Amdahl
    ps = [r[c]["processos"] for c in esc]
    pmax = max(ps + [32])
    xs = [1 + i * (pmax - 1) / 200 for i in range(201)]
    fig, ax = plt.subplots(figsize=(6, 4.2))
    ax.plot(xs, xs, "--", color="gray", label="Ideal (S = p)")
    ax.plot(xs, [1 / (f_seq + (1 - f_seq) / x) for x in xs], "-", color="tab:red",
            label=f"Amdahl (f = {f_seq:.4f})")
    ax.axhline(1 / f_seq, color="tab:red", lw=0.8, ls=":", label=f"Assíntota 1/f = {1 / f_seq:.1f}")
    ax.plot(ps, [r[c]["speedup"] for c in esc], "o-", color="tab:blue", label="Medido (mediana)")
    for c in esc:
        ax.annotate(c, (r[c]["processos"], r[c]["speedup"]), textcoords="offset points",
                    xytext=(5, -12), fontsize=8)
    ax.set_xscale("log", base=2)
    ax.set_yscale("log", base=2)
    ax.set_xlabel("Processos (p)")
    ax.set_ylabel("Speedup")
    ax.set_title("Speedup — série de escalabilidade (N = 5000)")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(DEST, "speedup.png"), dpi=150)

    # Eficiência
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(ps, [r[c]["eficiencia"] for c in esc], "o-", label="Medida")
    ax.plot(ps, [r[c]["amdahl"] / r[c]["processos"] for c in esc], "s--", color="tab:red",
            label="Limite de Amdahl")
    for c in esc:
        ax.annotate(c, (r[c]["processos"], r[c]["eficiencia"]), textcoords="offset points",
                    xytext=(5, 5), fontsize=8)
    ax.axhline(1, color="gray", ls="--", lw=0.8)
    ax.set_xlabel("Processos (p)")
    ax.set_ylabel("Eficiência (S/p)")
    ax.set_ylim(0, max(1.1, max(r[c]["eficiencia"] for c in esc) * 1.1))
    ax.set_title("Eficiência — série de escalabilidade")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(DEST, "eficiencia.png"), dpi=150)

    # Tempo por fase (barras empilhadas, medianas)
    for serie, nome, titulo in [(REDE, "fases-rede.png", "Série de rede (8 processos)"),
                                (PROC_NUCLEO, "fases-processos.png", "Série de processos por núcleo (1 nó)")]:
        cs = [c for c in serie if c in r]
        if not cs:
            continue
        fig, ax = plt.subplots(figsize=(6, 4))
        base = [0.0] * len(cs)
        for fz in FASES:
            v = [r[c][fz + "_mediana"] or 0 for c in cs]
            ax.bar(cs, v, bottom=base, label=NOMES_FASES[fz])
            base = [a + b for a, b in zip(base, v)]
        ax.set_ylabel("Tempo (s, mediana)")
        ax.set_xlabel("Nós × processos por nó")
        ax.set_title(titulo)
        ax.legend(fontsize=8)
        ax.grid(True, axis="y", alpha=0.3)
        fig.tight_layout()
        fig.savefig(os.path.join(DEST, nome), dpi=150)

    # Tempo de cálculo por processo (mediana entre repetições), uma linha por configuração
    fig, ax = plt.subplots(figsize=(7, 4))
    for c in [x for x in ["1x8", "2x8", "4x8", "1x16", "1x32"] if x in r]:
        ranks = sorted({p["rank"] for p in procs if p["config"] == c})
        med = [st.median([p["calculo"] for p in procs if p["config"] == c and p["rank"] == k])
               for k in ranks]
        ax.plot(ranks, med, "o-", ms=3, label=c)
    ax.set_xlabel("Rank")
    ax.set_ylabel("Tempo de cálculo (s, mediana)")
    ax.set_title("Tempo de cálculo de cada processo")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(DEST, "calculo-por-processo.png"), dpi=150)
    print("gráficos gravados em", DEST)


if __name__ == "__main__":
    main()
