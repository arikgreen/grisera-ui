"""Buduje tabele, wykresy i raport (Markdown + DOCX) z wyników testów wydania 3.1.

Liczby w raporcie pochodzą z plików w release-3.1-report/dane. Treść opisowa jest w report-template.md;
po ponownym pomiarze sprawdź, czy wnioski nadal odpowiadają danym.
"""
import json
import re
import subprocess

import docx
import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

from common import DATA_DIR, EQUIVALENT_PHRASES, PHRASES, REPORT_DIR, SCALES

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter  # noqa: E402

FIGURES, TABLES = REPORT_DIR / "wykresy", REPORT_DIR / "tabele"
NAMES = {"mongo": "MongoDB", "neo4j": "Neo4j"}
STYLE = {  # znacznik i typ linii rozróżniają bazy także w druku czarno-białym
    "mongo": {"color": "#2a78d6", "marker": "o", "linestyle": "-", "label": "MongoDB"},
    "neo4j": {"color": "#eb6834", "marker": "s", "linestyle": "--", "label": "Neo4j"},
}
SEARCHED = ["activities", "arrangements", "channels", "experiments", "life_activities", "measure_names", "measures",
            "modalities", "participants", "recordings", "scenarios"]


def number(value: float, digits: int = 1) -> str:
    return f"{value:,.{digits}f}".replace(",", " ").replace(".", ",")


def compare(frame: pd.DataFrame, keys: list) -> pd.DataFrame:
    """Statystyki opisowe i porównanie baz; iloraz > 1 oznacza, że Neo4j jest wolniejszy."""
    rng = np.random.default_rng(31)
    rows = []
    for key, group in frame.groupby(keys, sort=False):
        mongo, neo4j = (group[group.backend == b].time_ms.to_numpy() for b in NAMES)
        medians = [np.median(rng.choice(x, (5000, len(x))), axis=1) for x in (mongo, neo4j)]
        low, high = np.percentile(medians[1] / medians[0], [2.5, 97.5])
        u, p = stats.mannwhitneyu(neo4j, mongo, alternative="two-sided")
        row = dict(zip(keys, key if isinstance(key, tuple) else (key,)))
        for name, values in (("mongo", mongo), ("neo4j", neo4j)):
            row |= {f"{name}_median": np.median(values), f"{name}_mean": values.mean(), f"{name}_sd": values.std(ddof=1),
                    f"{name}_p95": np.percentile(values, 95), f"{name}_total": group[group.backend == name].total.iloc[0]}
        rows.append(row | {"n": len(mongo), "ratio": np.median(neo4j) / np.median(mongo), "ratio_low": low, "ratio_high": high,
                           "p": p, "cliff_delta": 2 * u / (len(mongo) * len(neo4j)) - 1})
    result = pd.DataFrame(rows)
    order = np.argsort(result.p.to_numpy())  # poprawka Holma
    adjusted = np.maximum.accumulate(result.p.to_numpy()[order] * (len(result) - np.arange(len(result))))
    result.loc[order, "p_holm"] = np.minimum(adjusted, 1)
    return result


def verdict(row) -> str:
    if row.p_holm >= 0.05:
        return "brak istotnej różnicy"
    return "MongoDB" if row.ratio > 1 else "Neo4j"


def comparison_table(result: pd.DataFrame, columns: dict) -> pd.DataFrame:
    table = pd.DataFrame({title: result[key] for key, title in columns.items()})
    for b, name in NAMES.items():
        table[f"{name}: mediana [ms]"] = result[f"{b}_median"].map(number)
        table[f"{name}: p95 [ms]"] = result[f"{b}_p95"].map(number)
    table["Neo4j / MongoDB [95% CI]"] = [f"{number(r.ratio, 2)} [{number(r.ratio_low, 2)}; {number(r.ratio_high, 2)}]" for r in result.itertuples()]
    table["Szybsza baza"] = [verdict(r) for r in result.itertuples()]
    return table


def save_figure(figure, name: str) -> None:
    for extension in ("png", "pdf"):
        figure.savefig(FIGURES / f"{name}.{extension}", dpi=300, bbox_inches="tight")
    plt.close(figure)


def line_panels(frame: pd.DataFrame, x: dict, xlabel: str, name: str, log_x: bool) -> None:
    """Mediana i rozstęp międzykwartylowy czasu; osobny panel dla każdej frazy, wspólna oś."""
    figure, axes = plt.subplots(1, len(PHRASES), figsize=(12, 3.3), sharey=True)
    for axis, (phrase, text) in zip(axes, PHRASES.items()):
        for backend, style in STYLE.items():
            part = frame[(frame.phrase == phrase) & (frame.backend == backend)]
            q = part.groupby("configuration").time_ms.quantile([.25, .5, .75]).unstack().loc[list(x)]
            axis.plot(list(x.values()), q[.5], linewidth=2, markersize=6, markeredgecolor="white", **style)
            axis.fill_between(list(x.values()), q[.25], q[.75], color=style["color"], alpha=.15, linewidth=0)
        axis.set(title=f"{phrase}: „{text}”", yscale="log")
        axis.set_xscale("log", base=10 if log_x else 2)
        if not log_x:
            axis.set_xticks(list(x.values()))
            axis.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}"))
        axis.yaxis.set_major_locator(LogLocator(subs=(1, 2, 5)))
        axis.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",")))
        axis.yaxis.set_minor_formatter(NullFormatter())
    axes[0].set_ylabel("Czas [ms], skala log.")
    figure.supxlabel(xlabel, fontsize=10, y=-.04)
    figure.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(.5, 1.1))
    save_figure(figure, name)


def spread_plot(frame: pd.DataFrame, name: str) -> None:
    figure, axis = plt.subplots(figsize=(8, 3.8))
    for offset, (backend, style) in zip((-.19, .19), STYLE.items()):
        low, median, high = (frame[frame.backend == backend].groupby("phrase").time_ms.quantile(q).loc[list(PHRASES)] for q in (.05, .5, .95))
        positions = np.arange(len(PHRASES)) + offset
        axis.bar(positions, median, width=.34, color=style["color"], hatch="" if backend == "mongo" else "///",
                 edgecolor="white", linewidth=0, label=style["label"], yerr=[median - low, high - median],
                 error_kw={"ecolor": "#333333", "elinewidth": 1.2, "capsize": 4})
        for x, top, value in zip(positions, high, median):
            axis.annotate(number(value, 0), (x, top), xytext=(0, 4), textcoords="offset points", ha="center", fontsize=8)
    axis.set_xticks(range(len(PHRASES)), [f"{k}\n„{v}”" for k, v in PHRASES.items()])
    axis.set(ylabel="Czas odpowiedzi [ms]", ylim=(0, None))
    axis.grid(axis="x", visible=False)
    axis.legend(frameon=False, ncol=2, loc="upper left")
    save_figure(figure, name)


def format_tables(path) -> None:
    """Dopasowuje szerokość kolumn do treści i zmniejsza czcionkę tabel, aby nie łamać słów."""
    document = docx.Document(path)
    section = document.sections[0]
    section.page_width, section.page_height = docx.shared.Cm(21), docx.shared.Cm(29.7)
    section.left_margin = section.right_margin = section.top_margin = section.bottom_margin = docx.shared.Cm(2.5)
    available = section.page_width - section.left_margin - section.right_margin
    for paragraph in document.paragraphs:
        if paragraph.text.startswith("Tabela "):
            paragraph.paragraph_format.keep_with_next = True
    for table in document.tables:
        cells = [[cell.text for cell in column.cells] for column in table.columns]
        words = [max(len(word) for text in column for word in text.split()) + 5 for column in cells]
        content = [max(len(text) for text in column) + 5 for column in cells]
        budget = 100  # przybliżona liczba znaków w wierszu przy czcionce 8 pt
        spare = max(budget - sum(words), 0)
        wanted = [max(c - w, 0) for c, w in zip(content, words)]
        share = min(1, spare / sum(wanted)) if sum(wanted) else 0
        widths = [w + share * e for w, e in zip(words, wanted)]
        table.autofit = False
        for column, width in zip(table.columns, widths):
            column.width = int(available * width / max(sum(widths), budget))
            for cell in column.cells:
                cell.width = column.width
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.space_before = paragraph.paragraph_format.space_after = docx.shared.Pt(1)
                    for run in paragraph.runs:
                        run.font.size = docx.shared.Pt(8)
        for row in table.rows:  # nie dziel wiersza między strony
            row._tr.get_or_add_trPr().append(docx.oxml.OxmlElement("w:cantSplit"))
    document.save(path)


def concurrency_plot(summary: pd.DataFrame, name: str) -> None:
    figure, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    for axis, column, label in ((axes[0], "rps", "Przepustowość [żądania/s]"), (axes[1], "median", "Mediana czasu odpowiedzi [ms]")):
        for backend, style in STYLE.items():
            part = summary[summary.backend == backend]
            axis.plot(part.users, part[column], linewidth=2, markersize=6, markeredgecolor="white", **style)
        axis.set_xscale("log", base=2)
        axis.set_xticks(sorted(summary.users.unique()))
        axis.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}"))
        axis.set(xlabel="Liczba równoczesnych klientów", ylabel=label, ylim=(0, None))
    figure.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(.5, 1.06))
    figure.tight_layout()
    save_figure(figure, name)


CACHE_DIR = DATA_DIR / "pamiec-podreczna"
CACHE_BLOCKS = {"1-domyslna": "domyślna", "2-2gib": "2 GiB", "3-2gib": "2 GiB", "4-domyslna": "domyślna"}
CACHE_KEYS = ["level", "experiment", "configuration", "phrase", "backend"]


def cache_plot(relative: pd.DataFrame, name: str) -> None:
    """Mediana i rozstęp międzykwartylowy po konfiguracjach; blok 1 i 4 mają te same ustawienia."""
    figure, axes = plt.subplots(1, 2, figsize=(9, 3.2), sharey=True)
    for axis, (level, title) in zip(axes, (("api", "Poziom API"), ("db", "Poziom bazy"))):
        for offset, (backend, style) in zip((-.06, .06), STYLE.items()):
            q = relative.xs((level, backend), level=("level", "backend")).quantile([.25, .5, .75])
            axis.errorbar(np.arange(len(CACHE_BLOCKS)) + offset, q.loc[.5], yerr=[q.loc[.5] - q.loc[.25], q.loc[.75] - q.loc[.5]],
                          linewidth=2, markersize=6, markeredgecolor="white", elinewidth=1.2, capsize=3, **style)
        axis.axhline(100, color="#999999", linewidth=.8)
        axis.set_xticks(range(len(CACHE_BLOCKS)), [f"blok {i}\n{label}" for i, label in enumerate(CACHE_BLOCKS.values(), 1)])
        axis.set(title=title, ylim=(90, 115))
    axes[0].set_ylabel("Czas względem średniej\nz czterech bloków [%]")
    figure.legend(*axes[0].get_legend_handles_labels(), loc="upper center", ncol=2, frameon=False, bbox_to_anchor=(.5, 1.08))
    figure.tight_layout()
    save_figure(figure, name)


def cache_results() -> tuple:
    """Porównuje domyślne ustawienia pamięci podręcznej z równym limitem 2 GiB (polecenie cache)."""
    frame = pd.concat([pd.read_csv(CACHE_DIR / block / "pomiary.csv", dtype={"configuration": str}).assign(block=block, cache=label)
                       for block, label in CACHE_BLOCKS.items()])
    frame = frame[frame.experiment != "overhead"]
    blocks = frame.groupby(CACHE_KEYS + ["block"]).time_ms.median().unstack()
    pooled = frame.groupby(CACHE_KEYS + ["cache"]).time_ms.median().unstack()
    cache_plot(blocks.div(blocks.mean(axis=1), axis=0) * 100, "pamiec-podreczna")

    ratios = pd.DataFrame({
        "2 GiB / domyślna": pooled["2 GiB"] / pooled["domyślna"],
        "Kontrola: domyślna, blok 4 / blok 1": blocks["4-domyslna"] / blocks["1-domyslna"],
        "Kontrola: 2 GiB, blok 3 / blok 2": blocks["3-2gib"] / blocks["2-2gib"],
        "2 GiB / domyślna bez bloku 1": pooled["2 GiB"] / blocks["4-domyslna"]})
    tables, values, rows = {}, {}, []
    for level, label in (("api", "API"), ("db", "baza")):
        for backend, name in NAMES.items():
            part = ratios.xs((level, backend), level=("level", "backend"))
            rows.append({"Poziom": label, "Baza": name} | {c: f"{number(part[c].median(), 2)} ({number(part[c].min(), 2)}–{number(part[c].max(), 2)})" for c in ratios})
    tables["pamiec_wplyw"] = pd.DataFrame(rows)

    rows = []
    for level, label in (("api", "API"), ("db", "baza")):
        for phrase in PHRASES:
            row = {"Poziom": label, "Fraza": phrase}
            times = pooled.loc[(level, "datasets", "8", phrase)]
            for cache in ("domyślna", "2 GiB"):
                row |= {f"{name}, {cache} [ms]": number(times.loc[b, cache]) for b, name in NAMES.items()}
            for cache in ("domyślna", "2 GiB"):
                row[f"Neo4j / MongoDB, {cache}"] = number(times.loc["neo4j", cache] / times.loc["mongo", cache], 2)
            rows.append(row)
    tables["pamiec_8_zbiorow"] = pd.DataFrame(rows)

    # Czy zmiana pamięci zmienia odpowiedź na pytanie, która baza jest szybsza?
    changed, total = [], 0
    for level in ("api", "db"):
        verdicts = {}
        for cache, part in frame[frame.level == level].groupby("cache"):
            result = compare(part, ["experiment", "configuration", "phrase"]).set_index(["experiment", "configuration", "phrase"])
            verdicts[cache] = result.apply(verdict, axis=1)
            values |= {f"cache.{level}.{cache}.min": number(result.ratio.min(), 2), f"cache.{level}.{cache}.max": number(result.ratio.max(), 2)}
        both = pd.DataFrame(verdicts)
        total += len(both)
        changed += [(level, *key, *row) for key, row in zip(both.index, both.to_numpy()) if row[0] != row[1]]
    print("Zmiany werdyktu po wyrównaniu pamięci:", changed)
    values |= {"cache.total": total, "cache.same": total - len(changed), "cache.changed": len(changed),
               "cache.measurements": number(len(frame), 0), "cache.repetitions": int(frame.repetition.max()) + 1}

    reads = [[int(x) for x in (CACHE_DIR / block / "neo4j-odczyt.txt").read_text().split()] for block in CACHE_BLOCKS]
    used = [json.loads((CACHE_DIR / block / "pamiec-mongodb.json").read_text())["bytes currently in the cache"] for block in CACHE_BLOCKS]
    values |= {"cache.neo4j_read_mb": number(max(end for _, end in reads) / 1e6, 0), "cache.mongo_used_mb": number(max(used) / 1e6, 0)}
    load = pd.concat([pd.read_csv(CACHE_DIR / block / "wspolbieznosc.csv").assign(block=block, cache=label) for block, label in CACHE_BLOCKS.items()])
    rps = load.drop_duplicates(["block", "users", "backend", "series"]).groupby(["cache", "backend"]).requests_per_second.median()
    values |= {f"cache.rps.{cache}.{backend}": number(v) for (cache, backend), v in rps.items()}
    return tables, values


def functional_results() -> tuple:
    report = json.loads((REPORT_DIR / "functional-results.json").read_text())

    def specs(suite, parents=()):
        for child in suite.get("suites", []):
            yield from specs(child, parents + (child["title"],))
        for spec in suite.get("specs", []):
            yield parents, spec

    rows, defects = {}, {}
    for suite in report["suites"]:
        for parents, spec in specs(suite):
            test = spec["tests"][0]
            found = [a["description"] for a in test["annotations"] if a["type"] == "defect"]
            for text in found:
                defect, description = text.split(": ", 1)
                defects.setdefault(defect, [description, set()])[1].add(spec["title"].split()[0])
            if test["status"] == "expected":
                status = f"defekt {found[0].split(':')[0]}" if found else "zaliczony"
            else:
                status = "NIEZALICZONY"
            backend = re.search(r"\[(MongoDB|Neo4j)\]", " ".join(parents))
            identifier, title = spec["title"].split(" ", 1)
            row = rows.setdefault((identifier, title), {"MongoDB": "–", "Neo4j": "–"})
            if backend:
                row[backend.group(1)] = status
            elif identifier.startswith("NEO"):
                row["Neo4j"] = status
            else:
                row["MongoDB"] = row["Neo4j"] = status
    table = pd.DataFrame([{"ID": i, "Sprawdzane zachowanie": t, **r} for (i, t), r in sorted(rows.items())])
    defect_table = pd.DataFrame([{"ID": k, "Opis": v[0], "Testy": ", ".join(sorted(v[1]))} for k, v in sorted(defects.items())])
    statuses = [spec["tests"][0] for suite in report["suites"] for _, spec in specs(suite)]
    with_defect = sum(any(a["type"] == "defect" for a in t["annotations"]) for t in statuses)
    unexpected = sum(t["status"] != "expected" for t in statuses)
    counts = {"tests_total": len(statuses), "tests_defect": with_defect, "tests_unexpected": unexpected,
              "tests_passed": len(statuses) - with_defect - unexpected, "defects": len(defects)}
    return table, defect_table, counts


def main() -> None:
    for directory in (FIGURES, TABLES):
        directory.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 9, "axes.titlesize": 9, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#999999", "axes.grid": True, "axes.axisbelow": True, "grid.color": "#e6e6e6",
                         "grid.linewidth": .6, "font.family": "DejaVu Sans", "pdf.fonttype": 42})
    frame = pd.read_csv(DATA_DIR / "pomiary.csv", dtype={"configuration": str})
    metadata = json.loads((DATA_DIR / "srodowisko.json").read_text())
    volumes = json.loads((DATA_DIR / "wolumen.json").read_text())
    searched = {v["scale"]: sum(v["documents"][c] for c in SEARCHED) for v in volumes}
    tables, values = {}, {}

    # Dane testowe
    tables["dane"] = pd.DataFrame([{
        "Profil": scale, "Zbiory": sum(v["scale"] == scale for v in volumes), "Czynności": v["documents"]["activities"],
        "Uczestnicy": v["documents"]["participants"], "Nagrania": v["documents"]["recordings"],
        "Przeszukiwane encje": searched[scale], "Wszystkie dokumenty": sum(v["documents"].values()), "Wszystkie węzły": sum(v["nodes"].values()),
    } for scale in SCALES for v in [next(x for x in volumes if x["scale"] == scale)]])
    values["mongo_storage_mb"] = number(sum(v["mongo_storage_bytes"] for v in volumes) / 1e6, 0)
    values["neo4j_storage_mb"] = number(int((DATA_DIR / "neo4j-rozmiar.txt").read_text().strip()) / 1e6, 0)
    values["documents"] = number(sum(sum(v["documents"].values()) for v in volumes) / 1e6, 2)
    values["nodes"] = number(sum(sum(v["nodes"].values()) for v in volumes) / 1e6, 2)

    # Porównania: jedna rodzina testów statystycznych na poziom
    results = {level: compare(frame[(frame.level == level) & (frame.experiment != "overhead")], ["experiment", "configuration", "phrase"])
               for level in ("db", "api")}
    pd.concat(results, names=["level"]).reset_index("level").to_csv(TABLES / "statystyki-pelne.csv", index=False, float_format="%.6g")
    for level, result in results.items():
        for experiment, title in (("scale", "Profil"), ("datasets", "Zbiory")):
            part = result[result.experiment == experiment].sort_values("phrase", kind="stable")
            part = part.sort_values("configuration", kind="stable", key=lambda c: c.map(SCALES.index) if experiment == "scale" else c.astype(int))
            values |= {f"{level}.{experiment}.ratio_min": number(part.ratio.min(), 2), f"{level}.{experiment}.ratio_max": number(part.ratio.max(), 2)}
            tables[f"{level}_{experiment}"] = comparison_table(part, {"configuration": title, "phrase": "Fraza"})
    parity = results["api"][(results["api"].experiment == "scale") & (results["api"].configuration == "heavy")].sort_values("phrase")
    tables["trafienia"] = pd.DataFrame({
        "Fraza": [f"{p} „{PHRASES[p]}”" for p in parity.phrase], "API MongoDB": parity.mongo_total.map(lambda v: number(v, 0)),
        "API Neo4j": parity.neo4j_total.map(lambda v: number(v, 0)),
        "Zgodność": ["tak" if a == b else "nie (D-4)" for a, b in zip(parity.mongo_total, parity.neo4j_total)]})

    # Koszt stały
    overhead = frame[frame.experiment == "overhead"].groupby("backend").time_ms.median()
    for backend in NAMES:
        values[f"overhead_{backend}"] = number(overhead[backend])
    for row in pd.concat(results.values(), keys=results, names=["level"]).reset_index("level").itertuples():
        key = f"{row.level}.{row.experiment}.{row.configuration}.{row.phrase}"
        values |= {f"{key}.mongo": number(row.mongo_median), f"{key}.neo4j": number(row.neo4j_median), f"{key}.ratio": number(row.ratio, 2)}

    # Współbieżność
    load = pd.read_csv(DATA_DIR / "wspolbieznosc.csv")
    throughput = load.drop_duplicates(["users", "backend", "series"]).groupby(["users", "backend"]).requests_per_second.median().rename("rps")
    latency = load.groupby(["users", "backend"]).time_ms.quantile([.5, .95]).unstack().rename(columns={.5: "median", .95: "p95"})
    summary = latency.join(throughput).reset_index()
    tables["wspolbieznosc"] = pd.DataFrame([{"Klienci": users} | {
        f"{NAMES[r.backend]}: {title}": number(getattr(r, column)) for column, title in (("rps", "żądania/s"), ("median", "mediana [ms]"), ("p95", "p95 [ms]"))
        for r in group.itertuples()} for users, group in summary.groupby("users")])
    for row in summary.itertuples():
        values |= {f"load.{row.users}.{row.backend}.rps": number(row.rps), f"load.{row.users}.{row.backend}.median": number(row.median)}

    # Wariant warunku Cypher
    variants = pd.read_csv(DATA_DIR / "wariant-zapytania.csv").groupby(["configuration", "variant"], sort=False).time_ms.median().unstack().loc[SCALES]
    generic, direct = variants["wszystkie właściwości (API)"], variants["wskazane pole"]
    recordings = {v["scale"]: v["documents"]["recordings"] for v in volumes}
    tables["wariant"] = pd.DataFrame({"Profil": SCALES, "Przeszukane nagrania": [number(recordings[x], 0) for x in SCALES],
                                      "Wszystkie właściwości (jak w API) [ms]": generic.map(number).to_list(),
                                      "Wskazane pole [ms]": direct.map(number).to_list(), "Iloraz": (generic / direct).map(lambda v: number(v, 1)).to_list()})
    for scale in SCALES:
        values[f"variant.{scale}"] = number(generic[scale] / direct[scale], 1)

    # Plany zapytań
    plans = metadata["plans"]
    tables["plan_neo4j"] = pd.DataFrame([{"Operator": o["operator"], "Wiersze": number(o["rows"], 0), "Odwołania do magazynu (db hits)": number(o["db_hits"], 0)}
                                         for o in plans["neo4j"]])
    values |= {"plan.mongo.stage": plans["mongo"]["stage"], "plan.mongo.examined": number(plans["mongo"]["docs_examined"], 0),
               "plan.mongo.returned": number(plans["mongo"]["returned"], 0)}

    cache_tables, cache_values = cache_results()
    tables |= cache_tables
    values |= cache_values

    tables["testy_funkcjonalne"], tables["defekty"], counts = functional_results()
    environment = metadata["environment"]
    values |= {"playwright": "1.49.1"} | counts | metadata["parameters"] | {k: v for k, v in environment.items() if k != "neo4j_settings"}
    values |= {"memory_gib": number(environment["memory_gib"]), "mongodb_cache_gib": number(environment["mongodb_cache_gib"]),
               "neo4j_heap": environment["neo4j_settings"]["server.memory.heap.max_size"],
               "neo4j_pagecache": environment["neo4j_settings"]["server.memory.pagecache.size"],
               "measurements": number((frame.experiment != "overhead").sum(), 0)}

    for level, label in (("db", "baza"), ("api", "api")):
        part = frame[frame.level == level]
        line_panels(part[part.experiment == "scale"], {s: searched[s] for s in SCALES}, "Liczba przeszukiwanych encji w zbiorze (skala log.)", f"{label}-skala", True)
        line_panels(part[part.experiment == "datasets"], {str(n): n for n in sorted(part[part.experiment == "datasets"].datasets.unique())},
                    "Liczba równocześnie przeszukiwanych zbiorów (profil heavy)", f"{label}-liczba-zbiorow", False)
    spread_plot(frame[(frame.level == "api") & (frame.experiment == "datasets") & (frame.configuration == "8")], "api-rozklad-8-zbiorow")
    concurrency_plot(summary, "api-wspolbieznosc")

    for name, table in tables.items():
        table.to_csv(TABLES / f"{name}.csv", index=False)
        values[f"table.{name}"] = table.to_markdown(index=False, disable_numparse=True)

    template = open("report-template.md").read()
    text = re.sub(r"\{\{(.+?)\}\}", lambda m: str(values[m.group(1).strip()]), template)
    (REPORT_DIR / "raport.md").write_text(text)
    subprocess.run(["pandoc", "raport.md", "-o", "raport.docx", "--metadata", "lang=pl-PL"], cwd=REPORT_DIR, check=True)
    format_tables(REPORT_DIR / "raport.docx")
    print(f"Raport: {REPORT_DIR / 'raport.docx'}")


if __name__ == "__main__":
    main()
