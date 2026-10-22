"""Creates condensate_dataset.csv by running the model on random inputs."""
import csv, random
from condensate_model import condensate

random.seed(42)
N = 5000
cols = ["T_out","RH_out","T_in","RH_in","f_out","airflow_m3h","T_coil",
        "contact","run_share","efficiency","capacity_kw",
        "T_mix","T_dew","condensing","dW_kg_per_kg","latent_kw","litres_day"]
with open("condensate_dataset.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(cols)
    for _ in range(N):
        x = dict(T_out=random.uniform(20,48), RH_out=random.uniform(.10,1.0),
                 T_in=random.uniform(18,30), RH_in=random.uniform(.30,.80),
                 f_out=random.uniform(0,1), airflow_m3h=random.uniform(100,800),
                 T_coil=random.uniform(2,20), contact=random.uniform(.4,1.0),
                 run_share=random.uniform(.1,1.0), efficiency=random.uniform(.3,1.0),
                 capacity_kw=random.uniform(1,10))
        r = condensate(x["T_out"],x["RH_out"],x["T_in"],x["RH_in"],x["f_out"],
                       x["airflow_m3h"],x["T_coil"],x["contact"],x["run_share"],
                       x["efficiency"],x["capacity_kw"])
        w.writerow([round(x[k],4) for k in cols[:11]] +
                   [round(r["T_mix"],3), round(r["T_dew"],3), int(r["condensing"]),
                    round(r["dW"],6), round(r["latent_kw"],4), round(r["litres_day"],4)])
print("wrote", N, "rows")
