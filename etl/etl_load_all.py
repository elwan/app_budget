"""
ETL de migration CSV historiques vers PostgreSQL
"""
import pandas as pd
from decimal import Decimal
import re

def clean_xof(v):
    if pd.isna(v): return None
    v = re.sub(r'[^\d,]', '', str(v)).replace(',', '.')
    return Decimal(v) if v else None

def load_abonnements(path, conn):
    df = pd.read_csv(path, sep=';', encoding='latin-1')
    # mapping budget_Annuelle_2023_2024.csv
    # TODO: insert projects + transactions
    return df

def load_projets(path, conn):
    # Suivie_des_dépenses_2026/2025...
    pass

if __name__ == "__main__":
    print("ETL prêt. Exécuter avec connexion PostgreSQL.")
