"""
ETL complet de migration CSV historiques vers PostgreSQL
"""
import pandas as pd
import re
from decimal import Decimal
import psycopg2
from psycopg2.extras import execute_values

def clean_money(v):
    if pd.isna(v): return None
    s = str(v)
    s = re.sub(r'[^\d,\.]', '', s).replace(',', '.')
    try: return Decimal(s)
    except: return None

def get_conn():
    return psycopg2.connect("dbname=budget_app user=postgres password=postgres host=localhost")

def upsert_project(cur, name, category=None, budget=None, advance=None, status=None, priority=None):
    cur.execute("""
        INSERT INTO projects(name,category,budget_initial_xof,advance_xof,status,priority)
        VALUES (%s,%s,%s,%s,%s,%s)
        ON CONFLICT (name) DO UPDATE SET
          category=COALESCE(EXCLUDED.category,projects.category),
          budget_initial_xof=COALESCE(EXCLUDED.budget_initial_xof,projects.budget_initial_xof)
        RETURNING id
    """, (name, category, budget, advance, status, priority))
    return cur.fetchone()[0]

def load_budget_annuelle(conn, path):
    df = pd.read_csv(path, sep=';', encoding='latin-1')
    cur = conn.cursor()
    for _,r in df.iterrows():
        name = str(r['Liste des services']).strip()
        cat = str(r['Catégorie']).strip()
        pid = upsert_project(cur, name, cat)
        amt_usd = clean_money(r['Montant en dollars /mensuel'])
        amt_xof = clean_money(r['Montant en CFA'])
        if amt_usd:
            cur.execute("""
                INSERT INTO transactions(project_id,description,amount_original,currency_original,amount_xof,exchange_rate_used)
                VALUES (%s,%s,%s,'USD',%s,623)
            """, (pid, name, amt_usd, amt_xof))
    conn.commit()

def load_ferme_budget(conn, path):
    df = pd.read_csv(path, encoding='latin-1')
    cur = conn.cursor()
    for _,r in df.iterrows():
        proj = str(r['Projet']).strip()
        desc = str(r['Depense']).strip()
        pid = upsert_project(cur, proj)
        amt = clean_money(r['Total'])
        if amt:
            cur.execute("""
                INSERT INTO transactions(project_id,description,amount_original,currency_original,amount_xof,transaction_date)
                VALUES (%s,%s,%s,'XOF',%s,%s)
            """, (pid, desc, amt, amt, None))
    conn.commit()

if __name__ == "__main__":
    conn = get_conn()
    load_budget_annuelle(conn, "/path/to/budget_Annuelle_2023_2024.csv")
    load_ferme_budget(conn, "/path/to/Ferme_budget.csv")
    print("ETL terminé")
