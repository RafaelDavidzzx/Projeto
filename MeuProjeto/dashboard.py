from datetime import datetime

import pandas as pd
import plotly.express as px
import streamlit as st

# ==========================================
# 1) CONFIGURAÇÕES GERAIS DO DASHBOARD
# ==========================================
st.set_page_config(page_title="Dashboard Atuarial - Manipulação e Análise", layout="wide")


# ==========================================
# 2) FUNÇÃO DE CARREGAMENTO E MANIPULAÇÃO (SEU CÓDIGO)
# ==========================================
@st.cache_data
def processar_dados():
    # Nome do arquivo original de entrada
    arquivo = "ambos os sexos.xlsx"

    # Leitura do Dado Bruto
    tabua_bruta = pd.read_excel(arquivo, skiprows=5, header=None)

    # Padronização e Tratamento da Base
    tabua = tabua_bruta.copy()
    tabua.columns = ["idade", "qx_por_mil", "dx", "lx", "Lx", "Tx", "ex"]
    tabua = tabua.dropna(how="all")

    # Padroniza valores textuais
    tabua["idade"] = tabua["idade"].replace({"90 ou mais": 90, "90+": 90})
    tabua["idade_num"] = pd.to_numeric(tabua["idade"], errors="coerce")
    tabua = tabua[tabua["idade_num"].notna()].copy()
    tabua["idade"] = tabua["idade_num"].astype(int)
    tabua.drop(columns=["idade_num"], inplace=True)

    # Converte numéricos
    cols_num = ["qx_por_mil", "dx", "lx", "Lx", "Tx", "ex"]
    for col in cols_num:
        tabua[col] = pd.to_numeric(tabua[col], errors="coerce")

    tabua = tabua.dropna(subset=["idade"])
    tabua = tabua.drop_duplicates(subset=["idade"])
    tabua = tabua.sort_values("idade").reset_index(drop=True)
    tabua_tratada = tabua.copy()

    # Validações de Integridade (para o relatório)
    idades_duplicadas = tabua_tratada["idade"].duplicated().sum()
    missing_idade = tabua_tratada["idade"].isnull().sum()
    missing_qx = tabua_tratada["qx_por_mil"].isnull().sum()
    qx_fora_intervalo = ((tabua_tratada["qx_por_mil"] < 0) | (tabua_tratada["qx_por_mil"] > 1000)).sum()

    # Criação da Base Analítica e Métricas Derivadas
    tabua_analitica = tabua_tratada.copy()
    tabua_analitica["qx"] = tabua_analitica["qx_por_mil"] / 1000.0
    tabua_analitica["px"] = 1.0 - tabua_analitica["qx"]
    tabua_analitica["Sx"] = tabua_analitica["lx"] / tabua_analitica["lx"].iloc[0]
    tabua_analitica["qx_calc"] = tabua_analitica["dx"] / tabua_analitica["lx"]
    tabua_analitica["dif_qx_informado_calc"] = tabua_analitica["qx"] - tabua_analitica["qx_calc"]
    tabua_analitica["inconsistencia_qx"] = tabua_analitica["dif_qx_informado_calc"].abs() > 1e-6

    # Probabilidade de sobrevivência até 90 anos
    if (tabua_analitica["idade"] == 90).any():
        l_90 = tabua_analitica.loc[tabua_analitica["idade"] == 90, "lx"].values[0]
        tabua_analitica["prob_sobreviver_ate_90_percentual"] = (l_90 / tabua_analitica["lx"]) * 100
        tabua_analitica.loc[tabua_analitica["idade"] > 90, "prob_sobreviver_ate_90_percentual"] = 0

    # Risco Relativo
    media_qx = tabua_analitica["qx"].mean()
    tabua_analitica["morte_relativa"] = tabua_analitica["qx"] / media_qx
    tabua_analitica["risco_maior_que_dobro_media"] = tabua_analitica["morte_relativa"] > 2

    # Outliers
    q1 = tabua_analitica["qx"].quantile(0.25)
    q3 = tabua_analitica["qx"].quantile(0.75)
    iqr = q3 - q1
    tabua_analitica["outlier_qx"] = (tabua_analitica["qx"] < (q1 - 1.5 * iqr)) | (
                tabua_analitica["qx"] > (q3 + 1.5 * iqr))

    # Dicionário de Integridade
    relatorio_integridade = {
        "Linhas Base Tratada": len(tabua_tratada),
        "Idades Duplicadas": idades_duplicadas,
        "Idades Missing": missing_idade,
        "Qx Missing": missing_qx,
        "Qx fora de limite (0 a 1)": qx_fora_intervalo,
        "Inconsistências Qx (Informado vs Calculado)": tabua_analitica["inconsistencia_qx"].sum(),
        "Outliers em Qx": tabua_analitica["outlier_qx"].sum()
    }

    return tabua_analitica, relatorio_integridade


# Tenta carregar a base
try:
    df_analitica, integridade = processar_dados()
except Exception as e:
    st.error(f"Erro na manipulação dos dados. Verifique o arquivo Excel. Erro: {e}")
    st.stop()

# ==========================================
# 3) BARRA LATERAL (FILTROS)
# ==========================================
st.sidebar.image("https://cdn-icons-png.flaticon.com/512/2936/2936690.png", width=100)  # Ícone ilustrativo
st.sidebar.header("Parâmetros de Análise")

idade_min = int(df_analitica["idade"].min())
idade_max = int(df_analitica["idade"].max())

faixa_idade = st.sidebar.slider(
    "Selecione a Faixa Etária:",
    min_value=idade_min, max_value=idade_max,
    value=(idade_min, idade_max)
)

# Filtro do DataFrame
df_filtrado = df_analitica[(df_analitica["idade"] >= faixa_idade[0]) & (df_analitica["idade"] <= faixa_idade[1])]

st.sidebar.markdown("---")
st.sidebar.info(
    "**Sobre o Projeto:**\n\n"
    "Este dashboard integra as análises da Tábua de Mortalidade, "
    "apresentando robustez técnica na manipulação de dados atuariais."
)

# ==========================================
# 4) CORPO PRINCIPAL DO DASHBOARD
# ==========================================
st.title("📊 Dashboard Analítico: Tábua de Mortalidade")
st.markdown("Análise interativa de risco de mortalidade e sobrevivência populacional.")

# --- KPIs Respostas das suas perguntas analíticas ---
st.subheader("Métricas Chave")
col1, col2, col3, col4 = st.columns(4)

idade_maior_risco = df_analitica.loc[df_analitica["qx"].idxmax(), "idade"]
l0 = df_analitica["lx"].iloc[0]
metade_l0 = l0 / 2
idade_mediana = df_analitica.loc[df_analitica["lx"] <= metade_l0, "idade"].iloc[0]

col1.metric("População Inicial ($l_0$)", f"{int(l0):,}".replace(",", "."))
col2.metric("Idade Mediana de Vida", f"{idade_mediana} anos", help="50% da população já morreu.")
col3.metric("Idade de Maior Risco", f"{idade_maior_risco} anos")
col4.metric("Esperança de Vida ($e_0$)", f"{df_analitica['ex'].iloc[0]:.2f} anos")

st.markdown("---")

# --- Abas de Navegação ---
tab1, tab2, tab3 = st.tabs(["📉 Visualizações Atuariais", "🧮 Base Analítica", "🛠️ Engenharia e Integridade"])

# ABA 1: Gráficos
with tab1:
    colA, colB = st.columns(2)

    with colA:
        st.markdown("**Evolução da Probabilidade de Morte ($q_x$)**")
        fig_qx = px.line(df_filtrado, x="idade", y="qx", markers=True, color_discrete_sequence=["#EF553B"])
        st.plotly_chart(fig_qx, use_container_width=True)

    with colB:
        st.markdown("**Função de Sobrevivência ($S_x$)**")
        fig_sx = px.area(df_filtrado, x="idade", y="Sx", color_discrete_sequence=["#00CC96"])
        st.plotly_chart(fig_sx, use_container_width=True)

    st.markdown("### Análise de Risco")
    st.markdown("As idades abaixo apresentam um risco de morte **maior que o dobro da média** geral da tábua:")
    df_risco = df_filtrado[df_filtrado["risco_maior_que_dobro_media"]].copy()
    if not df_risco.empty:
        df_risco["vezes_media"] = df_risco["morte_relativa"].round(2)
        st.dataframe(df_risco[["idade", "qx", "vezes_media"]].style.format({"qx": "{:.6f}", "vezes_media": "{:.2f}x"}),
                     use_container_width=True)
    else:
        st.success("Nenhuma idade na faixa selecionada possui risco superior ao dobro da média.")

# ABA 2: Base de Dados
with tab2:
    st.markdown("### Tábua de Mortalidade Filtrada")
    st.dataframe(
        df_filtrado[["idade", "lx", "dx", "qx_por_mil", "qx", "px", "Sx", "ex",
                     "prob_sobreviver_ate_90_percentual"]].style.format({
            "qx_por_mil": "{:.2f}",
            "qx": "{:.6f}",
            "px": "{:.6f}",
            "Sx": "{:.4f}",
            "ex": "{:.2f}",
            "prob_sobreviver_ate_90_percentual": "{:.2f}%"
        }),
        use_container_width=True
    )

# ABA 3: Integridade e Tratamento (Trazendo seus relatórios originais)
with tab3:
    st.markdown("### Relatório de Integridade da Base")
    st.markdown("Esta seção demonstra o domínio na manipulação de dados, garantindo a robustez técnica exigida.")

    df_integridade = pd.DataFrame(list(integridade.items()), columns=["Verificação", "Valor"])
    st.table(df_integridade)

    st.markdown("### Matriz de Correlação das Variáveis")
    matriz_corr = df_analitica[["idade", "qx", "ex", "lx"]].corr()
    st.dataframe(matriz_corr.style.background_gradient(cmap="Blues"), use_container_width=True)

    st.markdown("### Metadados e Processamento")
    st.json({
        "Data do Processamento": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Formato Original": "XLSX",
        "Total de Linhas": len(df_analitica),
        "Métricas Adicionadas": ["qx", "px", "Sx", "qx_calc", "morte_relativa", "outlier_qx"]
    })