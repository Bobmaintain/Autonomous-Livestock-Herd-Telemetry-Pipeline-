-- 1. Create a dimension table for animals

CREATE TABLE dim_animal (
    animal_id INT PRIMARY KEY,
    breed VARCHAR(50),
    birth_date DATE,
    weight_kg DECIMAL(5,2)
);

-- 2. Create a fact table for daily sensor logs
CREATE TABLE fact_sensor_logs (
    log_id INT AUTO_INCREMENT PRIMARY KEY,
    animal_id INT,
    log_timestamp TIMESTAMP,
    rumination_time_mins INT,
    step_count INT,
    body_temp_C Decimal (4,2),
    FOREIGN KEY(animal_id) REFERENCES dim_animal(animal_id)
);