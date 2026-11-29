# Importar bibliotecas
import pandas as pd
from pathlib import Path

# Definir las rutas
ruta_datos = Path("CombustibleRD")
ruta_limpios = Path("Datos limpios")
ruta_documentacion = Path("Documentacion")

# Verificar la carpeta de origen
if not ruta_datos.is_dir():
    raise FileNotFoundError(f"No existe la carpeta: {ruta_datos}")

# Crear las carpetas de salida
ruta_limpios.mkdir(parents=True, exist_ok=True)
ruta_documentacion.mkdir(parents=True, exist_ok=True)

# Buscar los datasets
archivos_excel = sorted(ruta_datos.rglob("*.xlsx"))
archivos_csv = sorted(ruta_datos.rglob("*.csv"))
archivos_datasets = archivos_excel + archivos_csv

print(f"Archivos encontrados: {len(archivos_datasets)}")

if len(archivos_datasets) != 10:
    raise ValueError("Se esperaban 10 datasets de origen.")

# Evitar confusiones entre archivos con el mismo nombre
nombres = [archivo.name for archivo in archivos_datasets]

if len(nombres) != len(set(nombres)):
    raise ValueError("Existen archivos de origen con nombres repetidos.")

# Inicializar el diccionario
datasets_limpios = {}


# Leer y limpiar inicialmente los datasets
for archivo in archivos_datasets:

    # Leer los archivos según su formato
    if archivo.suffix.lower() == ".xlsx":
        if archivo.name.startswith("BCRD -"):
            df = pd.read_excel(archivo, header=1)
        else:
            df = pd.read_excel(archivo)

    elif archivo.suffix.lower() == ".csv":
        df = pd.read_csv(archivo)

    # Diagnosticar el archivo original
    total_nulos = df.isna().sum().sum()
    total_duplicados = df.duplicated().sum()

    print(
        f"Hay {total_nulos} valores faltantes "
        f"y {total_duplicados} filas duplicadas en {archivo.name}"
    )

    # Diagnóstico especial del IPC
    if archivo.name == "IPC_articulos__2011_2026.xlsx":
        print(df.shape)
        print(df.head(10))
        print(df.isna().sum())

        print(df.loc[df["Diciembre"].isna(), "Año"].value_counts())

        print(df["Base IPC"].unique())

        datos_faltantes = df.loc[df["Diciembre"].isna(), ["Año", "Base IPC"]]

        print(datos_faltantes.value_counts())

        print(df.loc[df["Enero"].isna(), ["Año", "Base IPC"]].value_counts())

    # Crear una copia para realizar la limpieza
    df_limpio = df.copy()

    # Normalizar los encabezados
    df_limpio.columns = df_limpio.columns.str.strip()
    df_limpio.columns = df_limpio.columns.str.replace(r"\s{2,}", " ", regex=True)

    # Comprobar encabezados duplicados
    encabezados_duplicados = df_limpio.columns.duplicated().sum()

    print(f"Encabezados duplicados en {archivo.name}: " f"{encabezados_duplicados}")

    if encabezados_duplicados > 0:
        raise ValueError(f"Existen encabezados duplicados en {archivo.name}")

    # Identificar columnas de texto
    columnas_texto = df_limpio.select_dtypes(include=["object", "str"]).columns

    # Limpiar los textos sin alterar números
    for columna in columnas_texto:
        df_limpio[columna] = df_limpio[columna].map(
            lambda valor: valor.strip() if isinstance(valor, str) else valor
        )

    # Validar los valores faltantes
    nulos_despues = df_limpio.isna().sum().sum()

    if nulos_despues > total_nulos:
        raise ValueError(f"Aumentaron los nulos en {archivo.name}")

    print(f"Validación de nulos superada: {archivo.name}")

    # Guardar el DataFrame después de la limpieza
    datasets_limpios[archivo.name] = df_limpio


# Investigar los valores faltantes de la canasta básica
canasta = datasets_limpios["Costo_Canasta_quintiles_anio_2018_2026.xlsx"]

print("\nDIAGNÓSTICO DE LA CANASTA BÁSICA")

print(canasta.isna().sum())
print(canasta.isna().any(axis=1))
print(canasta.loc[canasta.isna().any(axis=1), "anio"])

nulos_columnas = canasta.isna().sum()
print(nulos_columnas[nulos_columnas > 0])


# Investigar los registros duplicados del IPC
ipc = datasets_limpios["IPC_articulos__2011_2026.xlsx"]

print("\nDIAGNÓSTICO DE DUPLICADOS DEL IPC")

print(ipc.loc[ipc.duplicated(keep=False)].head(10))

print(ipc.loc[ipc.duplicated(keep=False)]["Año"].value_counts())

print(ipc.loc[ipc.duplicated(keep=False)]["Base IPC"].value_counts())

# Contar las repeticiones exactas
conteo_repeticiones = ipc.value_counts(dropna=False)
print(conteo_repeticiones.value_counts())

# Crear una versión sin duplicados exactos
ipc_sin_duplicados = ipc.drop_duplicates().copy()

# Validar la eliminación
print(f"Filas originales del IPC: {ipc.shape[0]}")
print(f"Filas del IPC depurado: {ipc_sin_duplicados.shape[0]}")
print(f"Duplicados restantes: " f"{ipc_sin_duplicados.duplicated().sum()}")

duplicados_eliminados = ipc.shape[0] - ipc_sin_duplicados.shape[0]

if duplicados_eliminados != ipc.duplicated().sum():
    raise ValueError("Inconsistencia al eliminar duplicados del IPC.")

if ipc_sin_duplicados.duplicated().sum() != 0:
    raise ValueError("Todavía existen duplicados exactos en el IPC.")

# Actualizar el diccionario con el IPC depurado
datasets_limpios["IPC_articulos__2011_2026.xlsx"] = ipc_sin_duplicados


# Investigar anomalías de precios de combustibles
combustibles = datasets_limpios["precios-de-combustibles-2010-2026.xlsx"]

print("\nDIAGNÓSTICO DE COMBUSTIBLES")

# Convertir temporalmente el GLP a números para su revisión
valores_glp = pd.to_numeric(combustibles["GLP"], errors="coerce")

# Identificar registros donde el GLP sea cero
glp_ceros = combustibles.loc[valores_glp.eq(0)].copy()

# Conservar el índice de origen para identificar los registros
glp_ceros.insert(0, "indice_origen", glp_ceros.index)

print(f"Registros con GLP igual a cero: {len(glp_ceros)}")
print(glp_ceros)

# Identificar valores no nulos que no pudieron convertirse a números
glp_no_numericos = combustibles.loc[
    valores_glp.isna() & combustibles["GLP"].notna()
].copy()

print(f"Valores de GLP no numéricos: " f"{len(glp_no_numericos)}")

# Guardar las anomalías sin modificar los datos originales
glp_ceros.to_csv(
    ruta_documentacion / "anomalias_glp.csv", index=False, encoding="utf-8-sig"
)

glp_no_numericos.to_csv(
    ruta_documentacion / "glp_no_numericos.csv", index=False, encoding="utf-8-sig"
)


# Preparar el reporte de calidad
reporte_limpieza = []

print("\nVALIDACIÓN FINAL DE LOS DATASETS")

for archivo in archivos_datasets:

    # Leer nuevamente el archivo original
    if archivo.suffix.lower() == ".xlsx":
        if archivo.name.startswith("BCRD -"):
            df_original = pd.read_excel(archivo, header=1)
        else:
            df_original = pd.read_excel(archivo)

    elif archivo.suffix.lower() == ".csv":
        df_original = pd.read_csv(archivo)

    # Recuperar el DataFrame procesado
    df_final = datasets_limpios[archivo.name]

    # Obtener estadísticas del original
    filas_originales = df_original.shape[0]
    columnas_originales = df_original.shape[1]
    nulos_originales = df_original.isna().sum().sum()
    duplicados_originales = df_original.duplicated().sum()

    # Obtener estadísticas del procesado
    filas_finales = df_final.shape[0]
    columnas_finales = df_final.shape[1]
    nulos_finales = df_final.isna().sum().sum()
    duplicados_finales = df_final.duplicated().sum()

    # Determinar cuántas filas esperamos conservar
    if archivo.name == "IPC_articulos__2011_2026.xlsx":
        filas_esperadas = filas_originales - duplicados_originales
    else:
        filas_esperadas = filas_originales

    # Validar la cantidad de filas
    if filas_finales != filas_esperadas:
        raise ValueError(f"Cantidad inesperada de filas en {archivo.name}")

    # Validar la cantidad de columnas
    if columnas_finales != columnas_originales:
        raise ValueError(f"Cambió la cantidad de columnas en {archivo.name}")

    # Validar que no existan encabezados repetidos
    if df_final.columns.duplicated().any():
        raise ValueError(f"Encabezados duplicados en {archivo.name}")

    # Validar que no aumentaran los valores faltantes
    if nulos_finales > nulos_originales:
        raise ValueError(f"Aumentaron los nulos en {archivo.name}")

    # Comprobar los duplicados posteriores al procesamiento
    if duplicados_finales > duplicados_originales:
        raise ValueError(f"Aumentaron los duplicados en {archivo.name}")

    if archivo.name == "IPC_articulos__2011_2026.xlsx" and duplicados_finales != 0:
        raise ValueError("El IPC todavía contiene filas duplicadas.")

    # Preparar el nombre de salida
    nombre_salida = f"{archivo.stem}_limpio.csv"
    ruta_salida = ruta_limpios / nombre_salida

    # Exportar el DataFrame procesado
    df_final.to_csv(ruta_salida, index=False, encoding="utf-8-sig")

    # Leer nuevamente el CSV para comprobar la exportación
    df_verificado = pd.read_csv(ruta_salida, low_memory=False)

    # Comprobar dimensiones del archivo exportado
    if df_verificado.shape != df_final.shape:
        raise ValueError(f"Error de dimensiones en {nombre_salida}")

    # Comprobar que los encabezados se conservaron
    if list(df_verificado.columns) != list(df_final.columns):
        raise ValueError(f"Los encabezados cambiaron en {nombre_salida}")

    # Registrar las estadísticas de calidad
    reporte_limpieza.append(
        {
            "archivo": archivo.name,
            "archivo_salida": nombre_salida,
            "filas_originales": filas_originales,
            "filas_finales": filas_finales,
            "filas_eliminadas": filas_originales - filas_finales,
            "columnas_originales": columnas_originales,
            "columnas_finales": columnas_finales,
            "nulos_originales": nulos_originales,
            "nulos_finales": nulos_finales,
            "duplicados_originales": duplicados_originales,
            "duplicados_finales": duplicados_finales,
            "exportacion_verificada": True,
        }
    )

    print(f"Validado y exportado: {nombre_salida}")


# Generar el reporte de calidad
reporte = pd.DataFrame(reporte_limpieza)

reporte.to_csv(
    ruta_documentacion / "reporte_calidad_datos.csv", index=False, encoding="utf-8-sig"
)


# Preparar el informe de limpieza
observaciones = [
    "INFORME DE LIMPIEZA DE DATOS",
    "",
    "Proyecto: Análisis de precios de combustibles en República Dominicana",
    "",
    "1. PROCESAMIENTO GENERAL",
    "Se procesaron diez datasets mediante Python y Pandas.",
    "Se leyeron archivos Excel y CSV.",
    "Se normalizaron encabezados y espacios exteriores de textos.",
    "Se conservaron los archivos originales sin modificaciones.",
    "",
    "2. CANASTA BÁSICA",
    "Se identificaron doce valores faltantes en 2026.",
    "Los valores corresponden a noviembre y diciembre.",
    "Se conservaron como valores nulos.",
    "Su disponibilidad oficial queda pendiente de verificar.",
    "",
    "3. IPC POR ARTÍCULOS",
    f"Filas originales: {ipc.shape[0]}",
    f"Filas resultantes: {ipc_sin_duplicados.shape[0]}",
    f"Duplicados exactos eliminados: {duplicados_eliminados}",
    "Los valores faltantes existentes se conservaron.",
    "Las bases estadísticas deben respetarse durante el análisis.",
    "La estructura de los nulos requiere revisión documental.",
    "",
    "4. PRECIOS DE COMBUSTIBLES",
    f"Registros con GLP igual a cero: {len(glp_ceros)}",
    f"Valores no numéricos de GLP: {len(glp_no_numericos)}",
    "No se modificaron los valores anómalos.",
    "Las anomalías se registraron en archivos separados.",
    "Su interpretación requiere contraste con fuentes oficiales.",
    "",
    "5. VALIDACIONES",
    "Se verificaron las cantidades de filas y columnas.",
    "Se compararon los valores nulos antes y después.",
    "Se comprobaron los encabezados y duplicados.",
    "Se confirmó que los CSV exportados se pueden leer.",
    "Se comprobó la conservación de dimensiones y encabezados.",
    "",
    "6. LIMITACIONES",
    "La limpieza no certifica la exactitud de las fuentes originales.",
    "No se realizaron imputaciones ni interpolaciones.",
    "No se modificaron los precios originales.",
    "Las anomalías pendientes deben revisarse antes de interpretarlas.",
]

ruta_informe = ruta_documentacion / "informe_limpieza.txt"

ruta_informe.write_text("\n".join(observaciones), encoding="utf-8")


# Resumen final
archivos_finales = list(ruta_limpios.glob("*_limpio.csv"))

print("\nRESUMEN FINAL")

print(f"Datasets procesados: {len(reporte)}")
print(f"Archivos finales encontrados: {len(archivos_finales)}")
print(f"Duplicados del IPC eliminados: {duplicados_eliminados}")
print(f"Anomalías de GLP registradas: {len(glp_ceros)}")
print("Reporte de calidad generado correctamente.")
print("Proceso de limpieza finalizado.")
