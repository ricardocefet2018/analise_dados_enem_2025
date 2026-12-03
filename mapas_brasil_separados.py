import json
from urllib.request import urlretrieve
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable

# Considera participantes presentes nos dois dias e com as cinco notas
completos = df.dropna(subset=notas).copy()
completos = completos[
    (completos["TP_PRESENCA_CN"] == 1) &
    (completos["TP_PRESENCA_CH"] == 1) &
    (completos["TP_PRESENCA_LC"] == 1) &
    (completos["TP_PRESENCA_MT"] == 1)
].copy()

# Padroniza as siglas das UFs
completos["SG_UF_PROVA"] = (
    completos["SG_UF_PROVA"]
    .astype("string")
    .str.strip()
    .str.upper()
    .str.replace(r"[^A-Z]", "", regex=True)
)
completos["Média geral"] = completos[notas].mean(axis=1)

# A média geral inclui todos os participantes com notas válidas.
# Os mapas por dependência incluem apenas escolas com código informado.
publicas = completos[completos["TP_DEPENDENCIA_ADM_ESC"].isin([1, 2, 3])]
privadas = completos[completos["TP_DEPENDENCIA_ADM_ESC"] == 4]

conjuntos = {
    "geral": completos,
    "publicas": publicas,
    "privadas": privadas,
}
rotulos_mapas = {
    "geral": "Média geral das cinco provas por UF — ENEM 2025 (amostra)",
    "publicas": "Média das escolas públicas por UF — ENEM 2025 (amostra)",
    "privadas": "Média das escolas privadas por UF — ENEM 2025 (amostra)",
}
nomes_arquivos = {
    "geral": "04_mapa_notas_por_uf.png",
    "publicas": "05_mapa_escolas_publicas_por_uf.png",
    "privadas": "06_mapa_escolas_privadas_por_uf.png",
}

rankings_por_tipo = {}
for tipo, dados in conjuntos.items():
    ranking_tipo = dados.groupby("SG_UF_PROVA")["Média geral"].agg(["mean", "count"])
    ranking_tipo.columns = ["Média geral", "Participantes"]
    rankings_por_tipo[tipo] = ranking_tipo

print("Participantes com as cinco notas:", len(completos))
print("Participantes de escolas públicas com notas válidas:", len(publicas))
print("Participantes de escolas privadas com notas válidas:", len(privadas))
for tipo, ranking_tipo in rankings_por_tipo.items():
    print(f"\nMaiores médias por UF ({tipo}):")
    print(ranking_tipo.sort_values("Média geral", ascending=False).head(10).round(1))

arquivo_mapa = "data/estados_br.geojson"
endereco_mapa = "https://raw.githubusercontent.com/henriquemalvar/br-geojson/main/dist/estados.geojson"

if not os.path.exists(arquivo_mapa):
    try:
        urlretrieve(endereco_mapa, arquivo_mapa)
        print("\nMapa geográfico baixado com sucesso.")
    except Exception as erro:
        print("\nErro ao baixar o mapa:", erro)
        print("Baixe manualmente:", endereco_mapa)

if os.path.exists(arquivo_mapa):
    with open(arquivo_mapa, "r", encoding="utf-8") as arquivo_geo:
        estados = json.load(arquivo_geo)["features"]

    siglas_mapa = {
        str(estado["properties"]["sigla"]).strip().upper()
        for estado in estados
    }
    medias_com_amostra = pd.concat([
        ranking_tipo.loc[ranking_tipo["Participantes"] >= 30, "Média geral"]
        for ranking_tipo in rankings_por_tipo.values()
    ])

    if medias_com_amostra.empty:
        print("Não há UFs com pelo menos 30 participantes em nenhum dos três recortes.")
    else:
        minimo = medias_com_amostra.min()
        maximo = medias_com_amostra.max()
        if minimo == maximo:
            maximo = minimo + 1

        paleta = plt.get_cmap("YlOrRd")
        escala = Normalize(vmin=minimo, vmax=maximo)

        for tipo, ranking_tipo in rankings_por_tipo.items():
            ufs_coloridas = set(
                ranking_tipo.index[ranking_tipo["Participantes"] >= 30]
            ) & siglas_mapa
            print(f"\nUFs coloridas no mapa {tipo}: {len(ufs_coloridas)}")

            fig, ax = plt.subplots(figsize=(10, 9))
            for estado in estados:
                sigla = str(estado["properties"]["sigla"]).strip().upper()
                desenho = estado["geometry"]

                if sigla in ufs_coloridas:
                    nota = ranking_tipo.loc[sigla, "Média geral"]
                    cor = paleta(escala(nota))
                else:
                    cor = "#dedede"

                partes = [desenho["coordinates"]] if desenho["type"] == "Polygon" else desenho["coordinates"]
                for parte in partes:
                    contorno = parte[0]
                    x = [ponto[0] for ponto in contorno]
                    y = [ponto[1] for ponto in contorno]
                    ax.fill(x, y, color=cor, edgecolor="white", linewidth=0.7)

            ax.set_aspect("equal")
            ax.axis("off")
            ax.set_title(rotulos_mapas[tipo])
            barra = ScalarMappable(norm=escala, cmap=paleta)
            barra.set_array([])
            fig.colorbar(barra, ax=ax, label="Nota média (0 a 1000)", shrink=0.65)
            fig.text(
                0.5,
                0.07,
                "Cinza = menos de 30 participantes válidos ou UF sem dados",
                ha="center",
                fontsize=9,
            )
            plt.tight_layout()
            plt.savefig(f"graficos/{nomes_arquivos[tipo]}", dpi=160, bbox_inches="tight")
            plt.show()
else:
    print("Arquivo do mapa não disponível; os rankings foram calculados e salvos em CSV.")
