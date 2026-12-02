import time
from app import app, db
from models import RekamMedis
from mlxtend.preprocessing import TransactionEncoder
from mlxtend.frequent_patterns import fpgrowth, association_rules
import pandas as pd

with app.app_context():
    start = time.time()
    rekam_medis_all = RekamMedis.query.all()
    
    transactions_dict = {}
    for rm in rekam_medis_all:
        tanggal_str = rm.tanggal.strftime('%Y-%m-%d')
        dokter_key = rm.dokter.strip() if rm.dokter else 'umum'
        key = f"{tanggal_str}_{dokter_key}"
        if key not in transactions_dict:
            transactions_dict[key] = []
        item = rm.kode_icd if rm.kode_icd else rm.diagnosis[:50]
        if item and item not in transactions_dict[key]:
            transactions_dict[key].append(item)
            
    transactions = list(transactions_dict.values())
    
    te = TransactionEncoder()
    te_ary = te.fit(transactions).transform(transactions)
    df = pd.DataFrame(te_ary, columns=te.columns_)
    
    print("Running FP-growth with max_len=2...")
    t1 = time.time()
    frequent_itemsets = fpgrowth(df, min_support=0.10, use_colnames=True, max_len=2)
    t2 = time.time()
    print(f"FP-growth finished in {t2-t1:.2f}s. Found {len(frequent_itemsets)} itemsets.")
    
    print("Generating rules...")
    rules = association_rules(frequent_itemsets, metric="confidence", min_threshold=0.60, num_itemsets=len(frequent_itemsets))
    print(f"Rules generated in {time.time()-t2:.2f}s. Found {len(rules)} rules.")
