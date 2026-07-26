import pandas as pd
import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score, precision_recall_fscore_support

df_pred = pd.read_csv('data/processed/prediksi_test_per_model.csv')

def hitung_metrik(y_true, y_score):
    if len(np.unique(y_true)) < 2: return np.nan, np.nan, np.nan, np.nan, np.nan
    pr_auc = average_precision_score(y_true, y_score)
    roc_auc = roc_auc_score(y_true, y_score)
    y_pred = (y_score >= 0.5).astype(int)
    p, r, f1, _ = precision_recall_fscore_support(y_true, y_pred, average='binary', zero_division=0)
    return pr_auc, roc_auc, p, r, f1

models = ['transformer', 'lstm', 'gru', 'xgboost']
subsets = ['gabungan', 'bot_level1', 'bot_level2', 'bot_level3']
results = {}

csv_path = 'data/processed/hasil_evaluasi_v2_per_tingkat.csv'
res_df = pd.read_csv(csv_path)

for m in models:
    col_skor = f'skor_{m}'
    results[m] = {}
    for sub in subsets:
        if sub == 'gabungan':
            df_sub = df_pred
        else:
            df_sub = df_pred[(df_pred['tingkat_bot'] == sub.replace('bot_', '')) | (df_pred['tingkat_bot'] == 'none')]
            
        y_true = df_sub['label_asli'].to_numpy()
        y_score = df_sub[col_skor].to_numpy()
        
        pr_auc, roc_auc, p, r, f1 = hitung_metrik(y_true, y_score)
        results[m][sub] = pr_auc
        
        if m == 'xgboost':
            mask = (res_df['model'] == 'XGBoost') & (res_df['subset'] == sub)
            if mask.any():
                idx = res_df[mask].index[0]
                res_df.loc[idx, 'PR_AUC'] = pr_auc
                res_df.loc[idx, 'AUROC'] = roc_auc
                res_df.loc[idx, 'Precision'] = p
                res_df.loc[idx, 'Recall'] = r
                res_df.loc[idx, 'F1'] = f1

res_df.to_csv(csv_path, index=False)

print('=== PR-AUC GABUNGAN ===')
for m in models:
    print(f'{m.upper()}: {results[m]["gabungan"]:.4f}')

print('\n=== PR-AUC XGBoost PER TINGKAT ===')
for sub in subsets:
    print(f'{sub}: {results["xgboost"][sub]:.4f}')
    
print('\n=== HASIL AKHIR CSV ===')
print(res_df.to_string())
