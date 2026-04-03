

# ------------------------------------------------------------
# 1) IMPORTAÇÃO DAS BIBLIOTECAS
# ------------------------------------------------------------
import pandas as pd                      # manipulação de dados em tabelas
import numpy as np                       # operações numéricas
import matplotlib.pyplot as plt          # geração de gráficos
import os                                # manipulação de pastas e caminhos
import shutil                            # cópia de arquivos
import glob                              # busca de arquivos por padrão
from datetime import datetime            # geração de timestamp
from pathlib import Path                 # manipulação  de caminhos
# ------------------------------------------------------------
# 2) CONFIGURAÇÕES GERAIS DO PROJETO
# ------------------------------------------------------------

# Nome do arquivo original de entrada
arquivo = "ambos os sexos.xlsx"

# Nome da base para documentação
nome_base = "Tabua de mortalidade - ambos os sexos"

# Fonte da base
fonte_dados = "Arquivo local em Excel fornecido para análise atuarial"

# Método de obtenção
metodo_obtencao = "Download/manual - arquivo .xlsx"

# Formato original
formato_original = "XLSX"

# Gera timestamp para versionamento
agora = datetime.now().strftime("%Y%m%d_%H%M%S")

# Define a raiz do projeto de dados
raiz_dados = Path("dados")

# Define arquitetura de armazenamento em camadas
pastas = {
    "brutos": raiz_dados / "01_brutos",
    "tratados": raiz_dados / "02_tratados",
    "analiticos": raiz_dados / "03_analiticos",
    "documentacao": raiz_dados / "04_documentacao"
}

# Cria as pastas, se não existirem
for pasta in pastas.values():
    pasta.mkdir(parents=True, exist_ok=True)

print("\n" + "=" * 90)
print("INICIANDO PROCESSAMENTO DA TÁBUA DE MORTALIDADE")
print("=" * 90)

# ------------------------------------------------------------
# 3) LEITURA DO ARQUIVO ORIGINAL (DADO BRUTO)
# ------------------------------------------------------------

# Faz a leitura da planilha original
# skiprows=5 pula as linhas de cabeçalho descritivo
# header=None impede o pandas de assumir que a primeira linha útil é cabeçalho
tabua_bruta = pd.read_excel(
    arquivo,
    skiprows=5,
    header=None
)

# Salva cópia do arquivo original na camada de dados brutos
caminho_backup_bruto = pastas["brutos"] / f"backup_original_{agora}.xlsx"

try:
    shutil.copyfile(arquivo, caminho_backup_bruto)
    print(f"\n[OK] Arquivo bruto preservado em: {caminho_backup_bruto}")
except Exception as e:
    print(f"\n[AVISO] Não foi possível copiar o arquivo original. Erro: {e}")
    caminho_backup_bruto = None

# ------------------------------------------------------------
# 4) PADRONIZAÇÃO E TRATAMENTO DA BASE
# ------------------------------------------------------------

# Faz uma cópia da base bruta para preservar o objeto original em memória
tabua = tabua_bruta.copy()

# Nomeia manualmente as colunas da tabela
tabua.columns = [
    "idade",        # idade exata x
    "qx_por_mil",   # probabilidade de morte por mil
    "dx",           # número de mortes entre x e x+1
    "lx",           # número de sobreviventes na idade x
    "Lx",           # pessoas-anos vividos entre x e x+1
    "Tx",           # total de pessoas-anos a partir da idade x
    "ex"            # esperança de vida completa na idade x
]

# Remove linhas totalmente vazias
tabua = tabua.dropna(how="all")

# Padroniza valores textuais da última idade aberta
tabua["idade"] = tabua["idade"].replace({
    "90 ou mais": 90,
    "90+": 90
})

# Cria uma coluna auxiliar numérica para filtrar apenas idades válidas
tabua["idade_num"] = pd.to_numeric(tabua["idade"], errors="coerce")

# Mantém apenas linhas com idade numérica válida
tabua = tabua[tabua["idade_num"].notna()].copy()

# Converte idade para inteiro
tabua["idade"] = tabua["idade_num"].astype(int)

# Remove a coluna auxiliar
tabua.drop(columns=["idade_num"], inplace=True)

# Lista de colunas que devem ser convertidas para numérico
cols_num = ["qx_por_mil", "dx", "lx", "Lx", "Tx", "ex"]

# Converte colunas numéricas
for col in cols_num:
    tabua[col] = pd.to_numeric(tabua[col], errors="coerce")

print("\n=== DADOS FALTANTES APÓS CONVERSÃO DE TIPOS ===")
print(tabua.isnull().sum())

# Remove linhas sem idade
tabua = tabua.dropna(subset=["idade"])

# Remove duplicidade de idade, preservando a primeira ocorrência
tabua = tabua.drop_duplicates(subset=["idade"])

# Ordena por idade para garantir consistência atuarial
tabua = tabua.sort_values("idade").reset_index(drop=True)

# Cria base TRATADA separada da base ANALÍTICA
# Aqui ficam apenas dados limpos, tipados e padronizados
tabua_tratada = tabua.copy()

# ------------------------------------------------------------
# 5) VERIFICAÇÕES DE INTEGRIDADE DA BASE TRATADA
# ------------------------------------------------------------

# Validação de idades duplicadas
idades_duplicadas = tabua_tratada["idade"].duplicated().sum()

# Validação de valores faltantes
missing_idade = tabua_tratada["idade"].isnull().sum()
missing_qx_por_mil = tabua_tratada["qx_por_mil"].isnull().sum()

# Validação de valores negativos em colunas biométricas
negativos_qx_por_mil = (tabua_tratada["qx_por_mil"] < 0).sum()
negativos_dx = (tabua_tratada["dx"] < 0).sum()
negativos_lx = (tabua_tratada["lx"] < 0).sum()
negativos_Lx = (tabua_tratada["Lx"] < 0).sum()
negativos_Tx = (tabua_tratada["Tx"] < 0).sum()
negativos_ex = (tabua_tratada["ex"] < 0).sum()

# Verifica se a idade está ordenada de forma crescente
tabua_tratada["idade_diff"] = tabua_tratada["idade"].diff()
quebras_ordenacao = (tabua_tratada["idade_diff"].fillna(1) < 0).sum()

# Remove a coluna auxiliar da base tratada após a validação
tabua_tratada.drop(columns=["idade_diff"], inplace=True)

# ------------------------------------------------------------
# 6) CRIAÇÃO DA BASE ANALÍTICA E MÉTRICAS DERIVADAS
# ------------------------------------------------------------

# Faz cópia da base tratada para gerar métricas derivadas
tabua_analitica = tabua_tratada.copy()

# Cria qx em escala decimal a partir de qx por mil
tabua_analitica["qx"] = tabua_analitica["qx_por_mil"] / 1000.0

# Cria px pela relação px = 1 - qx
tabua_analitica["px"] = 1.0 - tabua_analitica["qx"]

# Função de sobrevivência S(x) = lx / l0
tabua_analitica["Sx"] = tabua_analitica["lx"] / tabua_analitica["lx"].iloc[0]

# Recalcula qx atuarialmente a partir de dx / lx
# qx original derivado de qx_por_mil para comparação
tabua_analitica["qx_calc"] = tabua_analitica["dx"] / tabua_analitica["lx"]

# Recalcula px a partir do qx calculado
tabua_analitica["px_calc"] = 1 - tabua_analitica["qx_calc"]

# Diferença entre qx informado e qx calculado
tabua_analitica["dif_qx_informado_calc"] = tabua_analitica["qx"] - tabua_analitica["qx_calc"]

# analisa se a diferença entre qx informado e qx calculado é relevante
tabua_analitica["inconsistencia_qx"] = tabua_analitica["dif_qx_informado_calc"].abs() > 1e-6

# Cálculo de outliers em qx usando IQR
q1 = tabua_analitica["qx"].quantile(0.25)
q3 = tabua_analitica["qx"].quantile(0.75)
iqr = q3 - q1

limite_inferior = q1 - 1.5 * iqr
limite_superior = q3 + 1.5 * iqr

tabua_analitica["outlier_qx"] = (
    (tabua_analitica["qx"] < limite_inferior) |
    (tabua_analitica["qx"] > limite_superior)
)

# Cálculo da probabilidade de sobreviver até 90 anos
if (tabua_analitica["idade"] == 90).any(): # Verifica se existe pelo menos um registro com idade igual a 90
    l_90 = tabua_analitica.loc[tabua_analitica["idade"] == 90, "lx"].values[0]  #Seleciona o valor de lx na idade 90\ loc[...] filtra a linha onde idade == 90 e pega a coluna "lx"

    tabua_analitica["prob_sobreviver_ate_90"] = l_90 / tabua_analitica["lx"]  # Calcula a probabilidade de um indivíduo na idade x sobreviver até os 90 anos
    tabua_analitica.loc[tabua_analitica["idade"] > 90, "prob_sobreviver_ate_90"] = 0 # Para idades maiores que 90, essa probabilidade não faz sentido
    tabua_analitica["prob_sobreviver_ate_90_percentual"] = tabua_analitica["prob_sobreviver_ate_90"] * 100 # Converte a probabilidade para percentual (multiplica por 100)
else:
    # Caso a idade 90 NÃO exista na base
    tabua_analitica["prob_sobreviver_ate_90"] = np.nan # Indica ausência de informação válida para cálculo
    tabua_analitica["prob_sobreviver_ate_90_percentual"] = np.nan # Também preenche a versão percentual com NaN
    print("\n[AVISO] A idade 90 não foi encontrada. A métrica de sobrevivência até 90 anos ficou como NaN.")  # Exibe um aviso no console informando o problema

#Risco relativo à média
media_qx = tabua_analitica["qx"].mean()
tabua_analitica["morte_relativa"] = tabua_analitica["qx"] / media_qx

#Indica idades com risco acima do dobro da média
tabua_analitica["risco_maior_que_dobro_media"] = tabua_analitica["morte_relativa"] > 2

#Verifica limites lógicos de qx e px
qx_fora_intervalo = ((tabua_analitica["qx"] < 0) | (tabua_analitica["qx"] > 1)).sum()
px_fora_intervalo = ((tabua_analitica["px"] < 0) | (tabua_analitica["px"] > 1)).sum()

# ------------------------------------------------------------
# 7)CONFIGURAÇÃO DE EXIBIÇÃO NO CONSOLE
# ------------------------------------------------------------
pd.set_option("display.max_rows", None) #Permite exibir todas as linhas do DataFrame no console
pd.set_option("display.max_columns", None) #Permite exibir todas as colunas do DataFrame no console
pd.set_option("display.width", 2000) #Define a largura máxima (em caracteres) da exibição no console
pd.set_option("display.max_colwidth", None) #Permite mostrar o conteúdo completo das células
pd.set_option("display.float_format", "{:,.6f}".format) #Define o formato padrão de exibição para números decimais

# ------------------------------------------------------------
# 8) RELATÓRIOS EXPLORATÓRIOS NO CONSOLE
# ------------------------------------------------------------
print("\n=== BASE TRATADA ===")
print(tabua_tratada) #Exibe no console todo o DataFrame chamado tabua_tratada (limpeza, padronização e tratamento)

print("\n=== RESUMO ESTRUTURAL FINAL ===")
print("Linhas:", len(tabua_tratada)) #Mostra a quantidade de linhas do DataFrame tabua_tratada, o len(tabua_tratada) retorna o número de registros/observações da base
print("Colunas:", len(tabua_tratada.columns)) #Mostra a quantidade de colunas do DataFrame, tabua_tratada.columns contém os nomes das colunas; len(xxx) conta quantas existem
print("Idade mínima:", tabua_tratada["idade"].min()) #Mostra a menor idade presente na coluna "idade" / .min() retorna o menor valor da série
print("Idade máxima:", tabua_tratada["idade"].max()) #Mostra a maior idade presente na coluna "idade" / .max() retorna o maior valor da série

print("\n=== TIPOS FINAIS DAS VARIÁVEIS ===")
print(tabua_tratada.dtypes) #Mostra o tipo de dado de cada coluna do DataFrame

print("\n=== DADOS FALTANTES FINAIS ===")
print(tabua_tratada.isnull().sum()) # Verifica quantos valores nulos existem em cada coluna / isnull() identifica valores ausentes / sum() soma quantos ausentes há em cada variável

print("\n=== ESTATÍSTICAS DESCRITIVAS ===")
print(tabua_tratada.describe(include="all")) # Gera estatísticas descritivas para todas as colunas / mostra média, desvio, mínimo, máximo, quartis etc.

print("\n=== MÉTRICAS ATUARIAIS: SOBREVIVÊNCIA ATÉ 90 ANOS ===")
resultado_90 = tabua_analitica[["idade", "prob_sobreviver_ate_90_percentual"]].head(10).copy() # Cria um novo DataFrame chamado resultado_90 contendo: a coluna "idade" e "prob_sobreviver_ate_90_percentual" / .copy() cria uma cópia independente para evitar alterações no DataFrame original
resultado_90["prob_sobreviver_ate_90_percentual"] = resultado_90["prob_sobreviver_ate_90_percentual"].map(
    lambda x: f"{x:.2f}%" if pd.notnull(x) else "NaN"
)
print(resultado_90.to_string(index=False)) # Imprime o DataFrame resultado_90 sem mostrar o índice das linhas / to_string(index=False) melhora a visualização tabular no console

print("\n=== IDADES COM RISCO DE MORTE MAIOR QUE O DOBRO DA MÉDIA ===")

# Filtra no DataFrame tabua_analitica apenas as linhas em que a coluna "risco_maior_que_dobro_media" seja True
# .copy() cria uma cópia para permitir alterações sem afetar a base original
idades_risco_dobro = tabua_analitica[tabua_analitica["risco_maior_que_dobro_media"]].copy()

#Cria uma nova coluna chamada "vezes_media"
#Essa coluna recebe o valor de "morte_relativa" arredondado para 2 casas decimais
#Isso facilita a interpretação do quanto o risco daquela idade supera a média
idades_risco_dobro["vezes_media"] = idades_risco_dobro["morte_relativa"].round(2)
print(idades_risco_dobro[["idade", "qx", "vezes_media"]].to_string(index=False)) #Imprime apenas as colunas "idade", "qx" e "vezes_media" / to_string(index=False) evita exibir o índice

print("\n=== MATRIZ DE CORRELAÇÃO ===")
matriz_correlacao = tabua_analitica[["idade", "qx", "ex", "lx"]].corr() #eleciona as colunas "idade", "qx", "ex" e "lx" e calcula a correlação entre elas (verifica como essas variáveis se relacionam entre si)
print(matriz_correlacao) #Imprime a matriz de correlaçã

print("\n=== FUNÇÕES BIOMÉTRICAS DA TÁBUA DE VIDA ===")

resultado_funcoes = tabua_analitica[["idade", "lx", "dx", "Sx", "qx", "px"]].head(15) #Cria um DataFrame chamado resultado_funcoes com as principais funções biométricas
print(resultado_funcoes.to_string(index=False)) #imprime no console sem mostrar o indice

# ------------------------------------------------------------
# 9) PERGUNTAS ANALÍTICAS
# ------------------------------------------------------------
print("\n=== PERGUNTAS ANALÍTICAS ===")

idade_maior_risco = tabua_analitica.loc[tabua_analitica["qx"].idxmax(), "idade"] #Encontra a idade com maior probabilidade de morte (qx máximo)
print(f"\n1) A idade com maior probabilidade de morte é: {idade_maior_risco} anos") #Imprime o resultado

l0 = tabua_analitica["lx"].iloc[0]    #Obtém o número inicial de sobreviventes da tábua (l0)
metade_l0 = l0 / 2        #Calcula metade da população inicial
idade_mediana_vida = tabua_analitica.loc[tabua_analitica["lx"] <= metade_l0, "idade"].iloc[0] #Encontra a idade em que a população de sobreviventes cai para metade
lx_mediana = tabua_analitica.loc[tabua_analitica["idade"] == idade_mediana_vida, "lx"].values[0] #Obtém o valor de lx nessa idade mediana

print(f"\n2) A idade em que metade da população inicial já morreu é: {idade_mediana_vida} anos")
print(f"Número de sobreviventes nessa idade: {lx_mediana}")

# ------------------------------------------------------------
# 10) GERAÇÃO DE GRÁFICOS
# ------------------------------------------------------------

# Gráfico da evolução de qx
plt.figure(figsize=(10, 5))
plt.plot(tabua_analitica["idade"], tabua_analitica["qx"])
plt.xlabel("Idade")
plt.ylabel("Probabilidade de morte (qx)")
plt.title("Evolução da probabilidade de morte por idade")
plt.grid(True)
plt.show()

# Gráfico da função de sobrevivência
plt.figure(figsize=(10, 5))
plt.plot(tabua_analitica["idade"], tabua_analitica["Sx"])
plt.xlabel("Idade")
plt.ylabel("Função de sobrevivência S(x)")
plt.title("Função de sobrevivência da tábua de vida")
plt.grid(True)
plt.show()

# ------------------------------------------------------------
# 11) RELATÓRIO DE INTEGRIDADE
# ------------------------------------------------------------

integridade = pd.DataFrame({
    "verificacao": [
        "linhas_base_tratada",
        "colunas_base_tratada",
        "idades_duplicadas",
        "missing_idade",
        "missing_qx_por_mil",
        "negativos_qx_por_mil",
        "negativos_dx",
        "negativos_lx",
        "negativos_Lx",
        "negativos_Tx",
        "negativos_ex",
        "quebras_ordenacao_idade",
        "qx_fora_intervalo_0_1",
        "px_fora_intervalo_0_1",
        "outliers_qx",
        "inconsistencias_qx_informado_vs_calculado"
    ],
    "valor": [
        len(tabua_tratada),
        len(tabua_tratada.columns),
        idades_duplicadas,
        missing_idade,
        missing_qx_por_mil,
        negativos_qx_por_mil,
        negativos_dx,
        negativos_lx,
        negativos_Lx,
        negativos_Tx,
        negativos_ex,
        quebras_ordenacao,
        qx_fora_intervalo,
        px_fora_intervalo,
        tabua_analitica["outlier_qx"].sum(),
        tabua_analitica["inconsistencia_qx"].sum()
    ]
})

print("\n=== RELATÓRIO DE INTEGRIDADE ===")
print(integridade.to_string(index=False))

# ------------------------------------------------------------
# 12) DOCUMENTAÇÃO COMPLETA DO SCHEMA
# ------------------------------------------------------------

schema_df = pd.DataFrame({
    "coluna": [
        "idade",
        "qx_por_mil",
        "dx",
        "lx",
        "Lx",
        "Tx",
        "ex",
        "qx",
        "px",
        "Sx",
        "qx_calc",
        "px_calc",
        "dif_qx_informado_calc",
        "inconsistencia_qx",
        "outlier_qx",
        "prob_sobreviver_ate_90",
        "prob_sobreviver_ate_90_percentual",
        "morte_relativa",
        "risco_maior_que_dobro_media"
    ],
    "tipo": [
        "int",
        "float",
        "float",
        "float",
        "float",
        "float",
        "float",
        "float",
        "float",
        "float",
        "float",
        "float",
        "float",
        "bool",
        "bool",
        "float",
        "float",
        "float",
        "bool"
    ],
    "camada": [
        "tratado",
        "tratado",
        "tratado",
        "tratado",
        "tratado",
        "tratado",
        "tratado",
        "analitico",
        "analitico",
        "analitico",
        "analitico",
        "analitico",
        "analitico",
        "analitico",
        "analitico",
        "analitico",
        "analitico",
        "analitico",
        "analitico"
    ],
    "descricao": [
        "Idade exata do indivíduo",
        "Probabilidade de morte entre x e x+1 expressa por mil",
        "Número de mortes entre x e x+1",
        "Número de sobreviventes na idade x",
        "Pessoas-anos vividos entre x e x+1",
        "Total de pessoas-anos vividos a partir da idade x",
        "Esperança de vida completa na idade x",
        "Probabilidade decimal de morte informada",
        "Probabilidade decimal de sobrevivência derivada de qx",
        "Função de sobrevivência acumulada S(x)=lx/l0",
        "Probabilidade de morte recalculada por dx/lx",
        "Probabilidade de sobrevivência recalculada por 1-qx_calc",
        "Diferença entre qx informado e qx calculado",
        "Indica divergência relevante entre qx informado e qx calculado",
        "Indica possível outlier em qx pelo método IQR",
        "Probabilidade de sobreviver da idade x até a idade 90",
        "Probabilidade de sobreviver até 90 anos em percentual",
        "Risco relativo de morte em relação à média de qx",
        "Indica idades com risco maior que o dobro da média"
    ]
})

print("\n=== DOCUMENTAÇÃO DO SCHEMA ===")
print(schema_df.to_string(index=False))

# ------------------------------------------------------------
# 13) DESCRIÇÃO FORMAL DA ARQUITETURA ADOTADA
# ------------------------------------------------------------

arquitetura_df = pd.DataFrame({
    "item": [
        "modelo_armazenamento",
        "camada_01_brutos",
        "camada_02_tratados",
        "camada_03_analiticos",
        "camada_04_documentacao",
        "versionamento",
        "reprodutibilidade",
        "integridade",
        "schema"
    ],
    "descricao": [
        "Armazenamento em arquivos locais organizados por camadas",
        "Preserva o arquivo-fonte original sem alterações",
        "Armazena base limpa, tipada, ordenada e padronizada",
        "Armazena métricas derivadas, relatórios e validações",
        "Armazena documentação da arquitetura, schema e manifestos",
        "Feito por timestamp no nome dos arquivos",
        "Garantida por script programático e geração padronizada de saídas",
        "Garantida por verificações de missing, duplicidade, limites lógicos e consistência",
        "Documentado por dicionário de dados com tipo, camada e descrição"
    ]
})

# ------------------------------------------------------------
# 14) DIAGRAMA TEXTUAL DOS DADOS
# ------------------------------------------------------------

diagrama_textual = f"""
ARQUITETURA DE DADOS ADOTADA

dados/
├── 01_brutos/
│   └── backup_original_{agora}.xlsx
├── 02_tratados/
│   ├── tabua_tratada_{agora}.csv
│   └── tabua_tratada_{agora}.xlsx
├── 03_analiticos/
│   ├── metricas_atuariais_{agora}.csv
│   ├── metricas_atuariais_{agora}.xlsx
│   ├── relatorio_integridade_{agora}.csv
│   ├── relatorio_integridade_{agora}.xlsx
│   ├── base_analitica_completa_{agora}.csv
│   └── base_analitica_completa_{agora}.xlsx
└── 04_documentacao/
    ├── schema_dados_{agora}.csv
    ├── schema_dados_{agora}.xlsx
    ├── arquitetura_adotada_{agora}.csv
    ├── documentacao_arquivos_{agora}.csv
    ├── metadados_base_{agora}.csv
    └── diagrama_dados_{agora}.txt
"""

print("\n=== DIAGRAMA TEXTUAL DOS DADOS ===")
print(diagrama_textual)

# ------------------------------------------------------------
# 15) DOCUMENTAÇÃO DOS ARQUIVOS GERADOS
# ------------------------------------------------------------

documentacao_arquivos = pd.DataFrame({
    "arquivo": [
        f"backup_original_{agora}.xlsx",
        f"tabua_tratada_{agora}.csv",
        f"tabua_tratada_{agora}.xlsx",
        f"metricas_atuariais_{agora}.csv",
        f"metricas_atuariais_{agora}.xlsx",
        f"base_analitica_completa_{agora}.csv",
        f"base_analitica_completa_{agora}.xlsx",
        f"relatorio_integridade_{agora}.csv",
        f"relatorio_integridade_{agora}.xlsx",
        f"schema_dados_{agora}.csv",
        f"schema_dados_{agora}.xlsx",
        f"arquitetura_adotada_{agora}.csv",
        f"documentacao_arquivos_{agora}.csv",
        f"metadados_base_{agora}.csv",
        f"diagrama_dados_{agora}.txt"
    ],
    "camada": [
        "bruto",
        "tratado",
        "tratado",
        "analitico",
        "analitico",
        "analitico",
        "analitico",
        "analitico",
        "analitico",
        "documentacao",
        "documentacao",
        "documentacao",
        "documentacao",
        "documentacao",
        "documentacao"
    ],
    "formato": [
        "xlsx",
        "csv",
        "xlsx",
        "csv",
        "xlsx",
        "csv",
        "xlsx",
        "csv",
        "xlsx",
        "csv",
        "xlsx",
        "csv",
        "csv",
        "csv",
        "txt"
    ],
    "descricao": [
        "Cópia preservada do arquivo original",
        "Base tratada em formato CSV",
        "Base tratada em formato Excel",
        "Conjunto resumido de métricas atuariais derivadas",
        "Conjunto resumido de métricas atuariais derivadas",
        "Base analítica completa com métricas e flags",
        "Base analítica completa com métricas e flags",
        "Relatório de verificações de integridade",
        "Relatório de verificações de integridade",
        "Dicionário de dados em CSV",
        "Dicionário de dados em Excel",
        "Descrição formal da arquitetura adotada",
        "Manifesto/documentação dos arquivos produzidos",
        "Metadados da base original e do processamento",
        "Diagrama textual da arquitetura de dados"
    ]
})

# ------------------------------------------------------------
# 16) METADADOS DA BASE
# ------------------------------------------------------------

metadados_base = pd.DataFrame({
    "campo": [
        "nome_base",
        "fonte_dados",
        "metodo_obtencao",
        "formato_original",
        "formato_saida_tratado",
        "formato_saida_analitico",
        "data_hora_processamento",
        "arquivo_entrada",
        "linhas_base_tratada",
        "colunas_base_tratada",
        "idade_minima",
        "idade_maxima"
    ],
    "valor": [
        nome_base,
        fonte_dados,
        metodo_obtencao,
        formato_original,
        "CSV e XLSX",
        "CSV e XLSX",
        agora,
        arquivo,
        len(tabua_tratada),
        len(tabua_tratada.columns),
        tabua_tratada["idade"].min(),
        tabua_tratada["idade"].max()
    ]
})

# ------------------------------------------------------------
# 17) SALVAMENTO DOS DADOS E DA DOCUMENTAÇÃO
# ------------------------------------------------------------

# ----- BASE TRATADA -----
caminho_tratado_csv = pastas["tratados"] / f"tabua_tratada_{agora}.csv"
caminho_tratado_xlsx = pastas["tratados"] / f"tabua_tratada_{agora}.xlsx"

tabua_tratada.to_csv(caminho_tratado_csv, index=False, encoding="utf-8-sig")
tabua_tratada.to_excel(caminho_tratado_xlsx, index=False)

# ----- MÉTRICAS ANALÍTICAS RESUMIDAS -----
metricas_atuariais = tabua_analitica[[
    "idade",
    "qx",
    "px",
    "Sx",
    "prob_sobreviver_ate_90",
    "prob_sobreviver_ate_90_percentual",
    "morte_relativa",
    "risco_maior_que_dobro_media",
    "outlier_qx",
    "inconsistencia_qx"
]].copy()

caminho_metricas_csv = pastas["analiticos"] / f"metricas_atuariais_{agora}.csv"
caminho_metricas_xlsx = pastas["analiticos"] / f"metricas_atuariais_{agora}.xlsx"

metricas_atuariais.to_csv(caminho_metricas_csv, index=False, encoding="utf-8-sig")
metricas_atuariais.to_excel(caminho_metricas_xlsx, index=False)

# ----- BASE ANALÍTICA COMPLETA -----
caminho_base_analitica_csv = pastas["analiticos"] / f"base_analitica_completa_{agora}.csv"
caminho_base_analitica_xlsx = pastas["analiticos"] / f"base_analitica_completa_{agora}.xlsx"

tabua_analitica.to_csv(caminho_base_analitica_csv, index=False, encoding="utf-8-sig")
tabua_analitica.to_excel(caminho_base_analitica_xlsx, index=False)

# ----- RELATÓRIO DE INTEGRIDADE -----
caminho_integridade_csv = pastas["analiticos"] / f"relatorio_integridade_{agora}.csv"
caminho_integridade_xlsx = pastas["analiticos"] / f"relatorio_integridade_{agora}.xlsx"

integridade.to_csv(caminho_integridade_csv, index=False, encoding="utf-8-sig")
integridade.to_excel(caminho_integridade_xlsx, index=False)

# ----- SCHEMA -----
caminho_schema_csv = pastas["documentacao"] / f"schema_dados_{agora}.csv"
caminho_schema_xlsx = pastas["documentacao"] / f"schema_dados_{agora}.xlsx"

schema_df.to_csv(caminho_schema_csv, index=False, encoding="utf-8-sig")
schema_df.to_excel(caminho_schema_xlsx, index=False)

# ----- DESCRIÇÃO DA ARQUITETURA -----
caminho_arquitetura_csv = pastas["documentacao"] / f"arquitetura_adotada_{agora}.csv"
arquitetura_df.to_csv(caminho_arquitetura_csv, index=False, encoding="utf-8-sig")

# ----- DOCUMENTAÇÃO DOS ARQUIVOS -----
caminho_documentacao_arquivos_csv = pastas["documentacao"] / f"documentacao_arquivos_{agora}.csv"
documentacao_arquivos.to_csv(caminho_documentacao_arquivos_csv, index=False, encoding="utf-8-sig")

# ----- METADADOS DA BASE -----
caminho_metadados_csv = pastas["documentacao"] / f"metadados_base_{agora}.csv"
metadados_base.to_csv(caminho_metadados_csv, index=False, encoding="utf-8-sig")

# ----- DIAGRAMA TEXTUAL -----
caminho_diagrama_txt = pastas["documentacao"] / f"diagrama_dados_{agora}.txt"
with open(caminho_diagrama_txt, "w", encoding="utf-8") as f:
    f.write(diagrama_textual)

print("\n[OK] Arquivos salvos com sucesso.")

# ------------------------------------------------------------
# 18) SCRIPT DE CARREGAMENTO ROBUSTO DOS DADOS
# ------------------------------------------------------------

print("\n" + "=" * 90)
print("SCRIPT DE CARREGAMENTO DOS DADOS ESTRUTURADOS")
print("=" * 90)

def obter_arquivo_mais_recente(pasta, padrao):
    """
    Retorna o arquivo mais recente dentro de uma pasta
    a partir de um padrão de nome.
    """
    arquivos = glob.glob(str(Path(pasta) / padrao))
    if not arquivos:
        return None
    return max(arquivos, key=os.path.getmtime)

# Busca automaticamente os arquivos mais recentes
arquivo_bruto_recente = obter_arquivo_mais_recente(pastas["brutos"], "backup_original_*.xlsx")
arquivo_tratado_recente = obter_arquivo_mais_recente(pastas["tratados"], "tabua_tratada_*.csv")
arquivo_analitico_recente = obter_arquivo_mais_recente(pastas["analiticos"], "metricas_atuariais_*.csv")
arquivo_schema_recente = obter_arquivo_mais_recente(pastas["documentacao"], "schema_dados_*.csv")

# Carrega apenas se os arquivos existirem
if arquivo_bruto_recente:
    bruto = pd.read_excel(arquivo_bruto_recente, header=None)
    print(f"\n[OK] Dado bruto carregado: {arquivo_bruto_recente}")
else:
    bruto = None
    print("\n[AVISO] Nenhum arquivo bruto encontrado.")

if arquivo_tratado_recente:
    tratado = pd.read_csv(arquivo_tratado_recente, encoding="utf-8-sig")
    print(f"[OK] Dado tratado carregado: {arquivo_tratado_recente}")
else:
    tratado = None
    print("[AVISO] Nenhum arquivo tratado encontrado.")

if arquivo_analitico_recente:
    analitico = pd.read_csv(arquivo_analitico_recente, encoding="utf-8-sig")
    print(f"[OK] Dado analítico carregado: {arquivo_analitico_recente}")
else:
    analitico = None
    print("[AVISO] Nenhum arquivo analítico encontrado.")

if arquivo_schema_recente:
    schema_carregado = pd.read_csv(arquivo_schema_recente, encoding="utf-8-sig")
    print(f"[OK] Schema carregado: {arquivo_schema_recente}")
else:
    schema_carregado = None
    print("[AVISO] Nenhum arquivo de schema encontrado.")

print("\nProcesso concluído com sucesso.")