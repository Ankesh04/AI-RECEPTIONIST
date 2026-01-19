-- Supabase table setup for patients
-- Run this SQL in your Supabase SQL editor

CREATE TABLE IF NOT EXISTS patients (
  id SERIAL PRIMARY KEY,
  patient_name VARCHAR(255) NOT NULL,
  patient_age INTEGER NOT NULL,
  patient_query TEXT NOT NULL,
  ward VARCHAR(50) NOT NULL,
  created_at TIMESTAMP DEFAULT NOW()
);

-- Create an index on ward for faster queries
CREATE INDEX IF NOT EXISTS idx_patients_ward ON patients(ward);

-- Create an index on created_at for time-based queries
CREATE INDEX IF NOT EXISTS idx_patients_created_at ON patients(created_at);
