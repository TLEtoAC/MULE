import pandas as pd
import os

engineered_dir = r"c:\Users\Prathmesh Tiwari\OneDrive\Desktop\coding\Mule\MULE\Data\Engineered"
files = [f for f in os.listdir(engineered_dir) if f.endswith(".csv")]

if files:
    df = pd.read_csv(os.path.join(engineered_dir, files[0]), nrows=1)
    print("Headers:", df.columns.tolist())
    print("Sample Data:", df.iloc[0].to_dict())
else:
    print("No CSV files found in Engineered directory.")
