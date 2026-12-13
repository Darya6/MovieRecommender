import pandas as pd

movies = pd.read_csv("artifacts/sasrec_backend/movies.csv")

print(movies.columns.tolist())
print(movies.head())