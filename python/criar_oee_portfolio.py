"""Cria o projeto OEE do zero: dados simulados, SQL (SQLite), CSVs e workbook do Tableau."""
import csv
import random
import shutil
import sqlite3
import uuid
from datetime import date, timedelta
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr as q

PROJ = Path.home() / "Documents" / "Projetos" / "oee-portfolio"
W, H = 1366, 720
FUNDO, BRANCO, TINTA, DESTAQUE, CINZA = "#f3f5f4", "#ffffff", "#17252a", "#0f7c6c", "#5d6b70"

SQL = """
-- Uma consulta por área de análise. Os dados são simulados.
CREATE VIEW vw_producao AS
SELECT data, CASE strftime('%m', data) WHEN '01' THEN 'Jan' WHEN '02' THEN 'Fev' WHEN '03' THEN 'Mar' WHEN '04' THEN 'Abr'
       WHEN '05' THEN 'Mai' WHEN '06' THEN 'Jun' WHEN '07' THEN 'Jul' WHEN '08' THEN 'Ago' WHEN '09' THEN 'Set'
       WHEN '10' THEN 'Out' WHEN '11' THEN 'Nov' ELSE 'Dez' END AS mes,
       CASE WHEN equipamento LIKE 'Envasadora%' THEN 'Gargalo' ELSE 'Demais' END AS destaque,
       CASE WHEN turno = '3º turno' THEN 'Gargalo' ELSE 'Demais' END AS destaque_turno, linha, equipamento, turno, categoria,
       horas_planejadas, horas_planejadas - horas_paradas AS horas_operando,
       (horas_planejadas - horas_paradas) * velocidade_ideal AS capacidade,
       produzido, produzido - refugo AS bom, refugo,
       ROUND(refugo * custo_unitario, 2) AS custo_refugo
FROM producao;

CREATE VIEW vw_paradas AS
SELECT data, linha, equipamento, turno, motivo, tipo, horas, 1 AS ocorrencias,
       CASE WHEN equipamento LIKE 'Envasadora%' THEN 'Gargalo' ELSE 'Demais' END AS destaque,
       ROUND(horas * 850, 2) AS custo_parada   -- premissa: R$ 850 por hora parada
FROM paradas;
"""


def criar_dados(con):
    random.seed(42)
    con.executescript("""
        CREATE TABLE producao(data, linha, equipamento, turno, categoria, horas_planejadas REAL,
                              horas_paradas REAL, velocidade_ideal REAL, produzido INT, refugo INT, custo_unitario REAL);
        CREATE TABLE paradas(data, linha, equipamento, turno, motivo, tipo, horas REAL);""")
    maquinas = {"Linha A": ["Misturador A", "Envasadora A", "Rotuladora A"],
                "Linha B": ["Misturador B", "Envasadora B", "Rotuladora B"]}
    motivos = [("Setup e troca de produto", "Planejada", 30), ("Falha mecânica", "Não planejada", 25),
               ("Falta de material", "Não planejada", 18), ("Ajuste de processo", "Não planejada", 15),
               ("Manutenção preventiva", "Planejada", 8), ("Falha elétrica", "Não planejada", 4)]
    produtos = {"Cabelos": 3.2, "Corpo e banho": 2.6, "Perfumaria": 7.5, "Cuidados faciais": 5.8}
    for d in (date(2026, 1, 1) + timedelta(i) for i in range(334)):
        if d.weekday() == 6:
            continue
        for linha, equipamentos in maquinas.items():
            for eq in equipamentos:
                for turno in ("1º turno", "2º turno", "3º turno"):
                    horas = min(random.expovariate(1 / (0.75 if "Envasadora" in eq else 0.45)), 4)
                    cat = random.choice(list(produtos))
                    feito = int((8 - horas) * 600 * random.uniform(0.87, 0.99))
                    refugo = int(feito * random.uniform(0.006, 0.035 if turno == "3º turno" else 0.025))
                    con.execute("INSERT INTO producao VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                                (str(d), linha, eq, turno, cat, 8, round(horas, 2), 600, feito, refugo, produtos[cat]))
                    if horas > 0.1:
                        m = random.choices(motivos, weights=[x[2] for x in motivos])[0]
                        con.execute("INSERT INTO paradas VALUES(?,?,?,?,?,?,?)",
                                    (str(d), linha, eq, turno, m[0], m[1], round(horas, 2)))


def exportar(con, visao, arquivo):
    cur = con.execute(f"SELECT * FROM {visao}")
    nomes = [c[0] for c in cur.description]
    linhas = cur.fetchall()
    with arquivo.open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([nomes, *linhas])
    tipo = lambda v: "integer" if isinstance(v, int) else "real" if isinstance(v, float) else "string"
    return {n: "date" if n == "data" else "string" if n == "mes" else tipo(v) for n, v in zip(nomes, linhas[0])}


# campos calculados: nome -> (fórmula, formato)
CALCS = {
    "Disponibilidade": ("SUM([horas_operando]) / SUM([horas_planejadas])", "p0.0%"),
    "Performance": ("SUM([produzido]) / SUM([capacidade])", "p0.0%"),
    "Qualidade": ("SUM([bom]) / SUM([produzido])", "p0.0%"),
    "OEE": ("SUM([horas_operando]) / SUM([horas_planejadas]) * SUM([produzido]) / SUM([capacidade]) "
            "* SUM([bom]) / SUM([produzido])", "p0.0%"),
}
MEDIDAS = {"integer", "real"}
# rótulo de cada gráfico, (fonte, dimensão, medida); medida calculada ou coluna somada
PAGINAS = [
    ("Visão Geral do OEE", "producao",
     [("OEE", "OEE"), ("Disponibilidade", "Disponibilidade"), ("Performance", "Performance"), ("Qualidade", "Qualidade")],
     [("OEE por mês", "mes", "OEE"), ("OEE por equipamento", "equipamento", "OEE", "destaque"),
      ("OEE por turno", "turno", "OEE")]),
    ("Perdas por Parada", "paradas",
     [("Custo das paradas (R$)", "custo_parada"), ("Horas paradas", "horas"), ("Número de paradas", "ocorrencias")],
     [("Horas paradas por motivo", "motivo", "horas"), ("Custo por equipamento (R$)", "equipamento", "custo_parada", "destaque"),
      ("Horas por tipo de parada", "tipo", "horas"), ("Horas paradas por turno", "turno", "horas")]),
    ("Qualidade e Refugo", "producao",
     [("Custo do refugo (R$)", "custo_refugo"), ("Unidades refugadas", "refugo"), ("Qualidade", "Qualidade")],
     [("Custo de refugo por categoria (R$)", "categoria", "custo_refugo"), ("Qualidade por turno", "turno", "Qualidade", "destaque_turno"),
      ("Refugo por equipamento", "equipamento", "refugo"), ("Refugo por mês", "mes", "refugo")]),
]

MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
LATERAL, ALERTA = "#102a33", "#e8633a"
NOVA_ID = lambda: "{%s}" % str(uuid.uuid4()).upper()
sid = lambda i=None: f"<simple-id uuid='{i or NOVA_ID()}' />"
run = lambda t, tam, cor, negrito="true": f"<formatted-text><run bold='{negrito}' fontcolor='{cor}' fontsize='{tam}'>{t}</run></formatted-text>"


def coluna(nome, tipos):
    if nome in CALCS:
        formula, formato = CALCS[nome]
        return (f"<column caption='{nome}' datatype='real' default-format='{formato}' name='[{nome}]' role='measure' "
                f"type='quantitative'><calculation class='tableau' formula={q(formula)} /></column>")
    medida = tipos[nome] in MEDIDAS
    return (f"<column datatype='{tipos[nome]}' name='[{nome}]' role='{'measure' if medida else 'dimension'}' "
            f"type='{'quantitative' if medida else 'nominal'}' />")


def instancia(nome, agg, deriv):
    medida = agg != "none"
    return (f"<column-instance column='[{nome}]' derivation='{deriv}' name='[{agg}:{nome}:{'qk' if medida else 'nk'}]' "
            f"pivot='key' type='{'quantitative' if medida else 'nominal'}' />")


def fonte(nome, tipos, pasta):
    cols = "".join(f"<column datatype='{t}' name='{n}' ordinal='{i}' />" for i, (n, t) in enumerate(tipos.items()))
    extras = "".join(coluna(c, tipos) for c in CALCS) if nome == "producao" else ""
    estilos = ""
    for campo in [c for c in tipos if c.startswith("destaque")]:
        extras += coluna(campo, tipos)
        estilos += (f"<encoding attr='color' field='[none:{campo}:nk]' type='palette'>"
                    f"<map to='{ALERTA}'><bucket>&quot;Gargalo&quot;</bucket></map>"
                    f"<map to='{DESTAQUE}'><bucket>&quot;Demais&quot;</bucket></map></encoding>")
    extras += "".join(instancia(c, "none", "None") for c in tipos if c.startswith("destaque"))
    return (f"<datasource caption='{nome}' inline='true' name='federated.{nome}' version='18.1'><connection class='federated'>"
            f"<named-connections><named-connection caption='{nome}' name='textscan.{nome}'>"
            f"<connection class='textscan' directory={q(pasta.as_posix())} filename='{nome}.csv' password='' server='' />"
            f"</named-connection></named-connections><relation connection='textscan.{nome}' name='{nome}.csv' "
            f"table='[{nome}#csv]' type='table'><columns character-set='UTF-8' header='yes' locale='en_US' separator=','>"
            f"{cols}</columns></relation></connection>{extras}<style><style-rule element='mark'>{estilos}</style-rule></style></datasource>")


def planilha(nome, titulo, ds, tipos, medida, dim=None, cor=None, herói=False):
    agg, deriv = ("usr", "User") if medida in CALCS else ("sum", "Sum")
    cols = coluna(medida, tipos)
    if medida in CALCS:
        cols += "".join(coluna(c, tipos) for c in tipos if f"[{c}]" in CALCS[medida][0])
    insts = instancia(medida, agg, deriv)
    ref = f"[federated.{ds}].[{agg}:{medida}:qk]"
    linhas, colunas, ordem, marca, codifica, rotulo = "", "", "", "Text", "", ""
    fundo = DESTAQUE if herói else BRANCO
    estilo = f"<style-rule element='table'><format attr='background-color' value='{fundo}' /></style-rule>"
    if dim:
        d = f"[federated.{ds}].[none:{dim}:nk]"
        cols += coluna(dim, tipos)
        insts += instancia(dim, "none", "None")
        marca = "Bar"
        vertical = dim == "mes"
        linhas, colunas = (ref, d) if vertical else (d, ref)
        if vertical:
            itens = "".join(f"<bucket>&quot;{m}&quot;</bucket>" for m in MESES)
            ordem = f"<manual-sort column='{d}' direction='ASC'><dictionary>{itens}</dictionary></manual-sort>"
        else:
            ordem = f"<computed-sort column='{d}' direction='DESC' using='{ref}' />"
        if cor:
            cols += coluna(cor, tipos)
            insts += instancia(cor, "none", "None")
            codifica = f"<color column='[federated.{ds}].[none:{cor}:nk]' />"
        estilo += (f"<style-rule element='axis'><format attr='display' class='0' field='{ref}' scope='{'rows' if vertical else 'cols'}' value='false' /></style-rule>"
                   f"<style-rule element='worksheet'><format attr='display-field-labels' scope='{'cols' if vertical else 'rows'}' value='false' /></style-rule>"
                   "<style-rule element='gridline'><format attr='line-visibility' scope='rows' value='off' />"
                   "<format attr='line-visibility' scope='cols' value='off' /></style-rule>")
        cabecalho = run(escape(titulo), 12, TINTA)
    else:
        estilo += "<style-rule element='cell'><format attr='text-align' value='center' /><format attr='vertical-align' value='center' /></style-rule>"
        rotulo = (f"<customized-label><formatted-text><run bold='true' fontcolor='{BRANCO if herói else TINTA}' fontsize='30'>"
                  f"&lt;{ref}&gt;</run></formatted-text></customized-label>")
        cabecalho = run(escape(titulo.upper()), 10, BRANCO if herói else CINZA)
    cor_marca = "" if cor else f"<format attr='mark-color' value='{DESTAQUE}' />"
    return (f"<worksheet name={q(nome)}><layout-options><title>{cabecalho}</title></layout-options>"
            f"<table><view><datasources><datasource caption='{ds}' name='federated.{ds}' /></datasources>"
            f"<datasource-dependencies datasource='federated.{ds}'>{cols}{insts}</datasource-dependencies>{ordem}"
            f"<aggregation value='true' /></view><style>{estilo}</style><panes><pane><view><breakdown value='auto' /></view>"
            f"<mark class='{marca}' /><encodings>{codifica}<text column='{ref}' /></encodings>{rotulo}<style><style-rule element='mark'>"
            f"<format attr='mark-labels-show' value='true' />{cor_marca}</style-rule>"
            f"</style></pane></panes><rows>{linhas}</rows><cols>{colunas}</cols></table>{sid()}</worksheet>")


def zona(i, x, y, w, h, extra, miolo="", fundo=BRANCO, margem=5):
    p = lambda v, total: round(v / total * 100000)
    return (f"<zone h='{p(h, H)}' id='{i}' {extra} w='{p(w, W)}' x='{p(x, W)}' y='{p(y, H)}'>{miolo}<zone-style>"
            f"<format attr='border-style' value='none' /><format attr='margin' value='{margem}' />"
            f"<format attr='background-color' value='{fundo}' /></zone-style></zone>")


def botao(i, y, rotulo, destino, ativo):
    miolo = (f"<button action={q('tabdoc:goto-sheet window-id=' + chr(34) + destino + chr(34))} button-type='text'>"
             f"<button-visual-state><caption>{escape(rotulo)}</caption>"
             f"<button-caption-font-style fontcolor='{BRANCO}' fontsize='11' bold='{'true' if ativo else 'false'}' />"
             f"<format attr='background-color' value='{DESTAQUE if ativo else LATERAL}' /></button-visual-state></button>")
    return zona(i, 14, y, 172, 44, "type-v2='dashboard-object'", miolo, DESTAQUE if ativo else LATERAL, 2)


def painel(atual, titulo, frase, ids, kpis, graficos):
    texto = "type-v2='text'"
    z = zona(2, 0, 0, 200, H, texto, run(" ", 8, LATERAL), LATERAL, 0)
    z += zona(3, 8, 14, 184, 44, texto, run("Fábrica 360", 18, BRANCO), LATERAL)
    z += zona(4, 8, 56, 184, 34, texto, run("Eficiência industrial", 10, "#9fc5c0", "false"), LATERAL)
    for n, (nome, destino) in enumerate(ids):
        z += botao(5 + n, 116 + n * 52, nome, destino, n == atual)
    z += zona(8, 8, 560, 184, 74, texto, run("OEE = Disponibilidade × Performance × Qualidade", 10, BRANCO, "false"), LATERAL)
    z += zona(9, 8, 652, 184, 56, texto, run("Dados simulados, jan a nov de 2026", 9, "#9fc5c0", "false"), LATERAL)
    z += zona(10, 208, 6, 1150, 40, texto, run(escape(titulo), 18, TINTA), FUNDO)
    z += zona(11, 208, 46, 1150, 34, texto, run(escape(frase), 11, ALERTA), FUNDO)
    largura = 1150 / len(kpis)
    pos = [(208 + i * largura, 84, largura, 106) for i in range(len(kpis))]
    if len(graficos) == 3:
        pos += [(208, 194, 1150, 250), (208, 448, 700, 266), (908, 448, 450, 266)]
    else:
        pos += [(208, 194, 575, 260), (783, 194, 575, 260), (208, 454, 575, 260), (783, 454, 575, 260)]
    for i, (nome, p) in enumerate(zip(kpis + graficos, pos)):
        z += zona(12 + i, *p, f"name={q(nome)}", fundo=DESTAQUE if i == 0 else BRANCO)
    return (f"<dashboard name={q(titulo)}><style><style-rule element='table'><format attr='background-color' value='{FUNDO}' />"
            f"</style-rule></style><size maxheight='{H}' maxwidth='{W}' minheight='{H}' minwidth='{W}' />"
            f"<zones><zone h='100000' id='1' type-v2='layout-basic' w='100000' x='0' y='0'>{z}</zone></zones>{sid()}</dashboard>")


def janelas(titulo, ident, nomes):
    cartoes = ("<cards><edge name='left'><strip size='160'><card type='pages' /><card type='filters' /><card type='marks' />"
               "</strip></edge><edge name='top'><strip size='2147483647'><card type='columns' /></strip>"
               "<strip size='2147483647'><card type='rows' /></strip></edge></cards>")
    vistas = "".join(f"<viewpoint name={q(n)}><zoom type='entire-view' /></viewpoint>" for n in nomes)
    return (f"<window class='dashboard' name={q(titulo)}><viewpoints>{vistas}</viewpoints><active id='-1' />{sid(ident)}</window>",
            "".join(f"<window class='worksheet' name={q(n)}>{cartoes}{sid()}</window>" for n in nomes))


def conclusoes(con):
    """Frase principal de cada página, calculada a partir dos dados."""
    um = lambda s: con.execute(s).fetchone()
    br = lambda v: f"{v:.1f}".replace(".", ",")
    oee = dict(con.execute("SELECT destaque, 100.0 * SUM(horas_operando) / SUM(horas_planejadas) * SUM(produzido) / SUM(capacidade) "
                           "* SUM(bom) / SUM(produzido) FROM vw_producao GROUP BY destaque"))
    motivo, parte = um("SELECT motivo, 100.0 * SUM(horas) / (SELECT SUM(horas) FROM vw_paradas) FROM vw_paradas GROUP BY motivo ORDER BY 2 DESC")
    turnos = dict(con.execute("SELECT turno, 100.0 * SUM(bom) / SUM(produzido) FROM vw_producao GROUP BY turno"))
    pior = min(turnos, key=turnos.get)
    return [f"▲ Gargalo nas envasadoras: OEE de {br(oee['Gargalo'])}% contra {br(oee['Demais'])}% nos demais equipamentos.",
            f"▲ Principal causa de parada: {motivo.lower()}, com {br(parte)}% das horas paradas.",
            f"▲ O {pior} tem a menor qualidade: {br(turnos[pior])}%."]


def main():
    for pasta in ("python", "sql", "dados", "tableau", "imagens"):
        (PROJ / pasta).mkdir(parents=True, exist_ok=True)
    (PROJ / "sql" / "views.sql").write_text(SQL, encoding="utf-8")
    banco = PROJ / "dados" / "oee.db"
    banco.unlink(missing_ok=True)
    con = sqlite3.connect(banco)
    criar_dados(con)
    con.executescript(SQL)
    con.commit()
    tipos = {n: exportar(con, f"vw_{n}", PROJ / "dados" / f"{n}.csv") for n in ("producao", "paradas")}
    frases = conclusoes(con)
    con.close()

    ids = [(nome, NOVA_ID()) for nome in ("Visão Geral", "Paradas", "Qualidade")]
    folhas, paineis, wd, ws = [], [], [], []
    for p, (titulo, ds, kpis, graficos) in enumerate(PAGINAS):
        nk = [f"P{p + 1} {k[0]}" for k in kpis]
        ng = [f"P{p + 1} {g[0]}" for g in graficos]
        folhas += [planilha(n, r, ds, tipos[ds], m, herói=i == 0) for i, (n, (r, m)) in enumerate(zip(nk, kpis))]
        folhas += [planilha(n, g[0], ds, tipos[ds], g[2], g[1], g[3] if len(g) > 3 else None) for n, g in zip(ng, graficos)]
        paineis.append(painel(p, titulo, frases[p], ids, nk, ng))
        a, b = janelas(titulo, ids[p][1], nk + ng)
        wd.append(a)
        ws.append(b)

    manifesto = ("<document-format-change-manifest><BasicButtonObject /><BasicButtonObjectTextSupport /><SheetIdentifierTracking />"
                 "<SortTagCleanup /><WindowsPersistSimpleIdentifiers /></document-format-change-manifest>")
    xml = ("<?xml version='1.0' encoding='utf-8' ?>\n<workbook source-build='2026.3.1 (20263.26.1110.1931)' source-platform='win' "
           f"version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>{manifesto}"
           f"<datasources>{''.join(fonte(n, t, PROJ / 'dados') for n, t in tipos.items())}</datasources>"
           f"<worksheets>{''.join(folhas)}</worksheets><dashboards>{''.join(paineis)}</dashboards>"
           f"<windows>{''.join(wd + ws)}</windows></workbook>")
    saida = PROJ / "tableau" / "oee.twb"
    saida.write_text(xml, encoding="utf-8")

    (PROJ / ".gitignore").write_text("*.db\n__pycache__/\n*.hyper\n*.twbr\n", encoding="utf-8")
    if not (PROJ / "README.md").exists(): (PROJ / "README.md").write_text(
        "# OEE industrial: onde a fábrica perde eficiência\n\nProjeto de portfólio com **dados simulados** (jan a nov de 2026).\n\n"
        "**Fluxo:** Python gera os dados, SQL (SQLite) modela as visões, Tableau apresenta.\n\n"
        "**OEE** = Disponibilidade x Performance x Qualidade.\n\n**Premissa:** hora parada custa R$ 850.\n\n## Conclusões\n\n"
        + "".join(f"- {f[2:]}\n" for f in frases)
        + "\n## Como rodar\n`python python/criar_oee_portfolio.py` e abrir `tableau/oee_v2.twb`.\n", encoding="utf-8")
    destino = PROJ / "python" / "criar_oee_portfolio.py"
    if Path(__file__).resolve() != destino.resolve():
        shutil.copy2(__file__, destino)
    print("Pronto! Abra:", saida)


if __name__ == "__main__":
    main()