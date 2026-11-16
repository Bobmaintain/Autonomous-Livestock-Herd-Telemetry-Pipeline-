import pandas as pd
import numpy as np


def run_livestock_etl():
    # STEP 1: EXTRACTION (ingest raw, messy sensor CSV data)
    raw_data = pd.read_csv("raw_iot_collars.csv")

    # STEP 2: TRANSFORMATION (Data Engineering and Cleaning)
    # Drop rows missing crucial identifiers
    cleaned_df = raw_data.dropna(subset=['animal_id'])

    # Handle sensor anomalies (e.g., if a thermometer glitched and read 0℃ or 99℃)
    # Normal cow body tem is roughly 38.5℃ - 39.3℃
    cleaned_df['body_temp_c'] = np.where((cleaned_df['body_temp_c'] < 35) | (cleaned_df['body_temp_c'] > 42),
                                         np.nan, cleaned_df['body_temp_c'])

    # Fill extreme temperatures anomalies with the herd average
    mean_temp = cleaned_df['body_temp_c'].mean()
    cleaned_df['body_temp_c'] = cleaned_df['body_temp_c'].fillna(mean_temp)

    # Convert timestamps to proper  SQL format
    cleaned_df['log_timestamp'] = pd.to_datetime(cleaned_df['log_timestamp'])

    # STEP 3: LOADING (Pseudocode for writing to SQL database)
    # In a real environment, you would use SQLAchemy to push to the database:
    # cleaned_df.to_sql('fact_sensor_logs', con=db_engine, if_exists='append', index=False)
    print("ETL successfully completed. Pipeline run clean.")


if __name__ == "__main__":
    run_livestock_etl()

