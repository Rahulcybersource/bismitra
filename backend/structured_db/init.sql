-- BIS Mitra Database Initialization Script
-- Run on PostgreSQL startup via docker-compose

-- ===========================================
-- Extensions
-- ===========================================
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- ===========================================
-- Enums
-- ===========================================
CREATE TYPE scheme_type AS ENUM ('SCHEME_I', 'SCHEME_II', 'FMCS', 'ECO_MARK', 'HALLMARKING');
CREATE TYPE nabl_status AS ENUM ('ACCREDITED', 'NOT_ACCREDITED', 'EXPIRED');

-- ===========================================
-- Tables
-- ===========================================

-- Testing Laboratories
CREATE TABLE IF NOT EXISTS testing_labs (
    lab_id VARCHAR(20) PRIMARY KEY,
    lab_name VARCHAR(255) NOT NULL,
    address TEXT NOT NULL,
    city VARCHAR(100) NOT NULL,
    state VARCHAR(100) NOT NULL,
    pincode VARCHAR(10) NOT NULL,
    contact_person VARCHAR(255),
    email VARCHAR(255),
    phone VARCHAR(50),
    is_codes_covered TEXT[] NOT NULL,
    nabl_accredited BOOLEAN DEFAULT true,
    nabl_cert_number VARCHAR(50),
    nabl_validity DATE,
    nabl_status nabl_status DEFAULT 'ACCREDITED',
    bis_recognized BOOLEAN DEFAULT true,
    bis_recognition_date DATE,
    scope_of_recognition TEXT,
    latitude DECIMAL(10, 8),
    longitude DECIMAL(11, 8),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- QCO Mandatory Products
CREATE TABLE IF NOT EXISTS qco_products (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    hsn_code VARCHAR(20) NOT NULL,
    product_category VARCHAR(255) NOT NULL,
    product_description TEXT NOT NULL,
    applicable_is_codes TEXT[] NOT NULL,
    scheme scheme_type NOT NULL,
    mandatory BOOLEAN DEFAULT true,
    gazette_notification VARCHAR(255),
    effective_date DATE,
    remarks TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Certification Fees
CREATE TABLE IF NOT EXISTS certification_fees (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    scheme scheme_type NOT NULL,
    fee_category VARCHAR(100) NOT NULL,
    fee_name VARCHAR(255) NOT NULL,
    fee_amount NUMERIC(12, 2),
    fee_type VARCHAR(50), -- 'fixed', 'percentage', 'per_man_day', 'actuals'
    fee_description TEXT,
    conditions TEXT,
    effective_from DATE DEFAULT CURRENT_DATE,
    effective_to DATE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Lab Testing Estimates
CREATE TABLE IF NOT EXISTS lab_testing_estimates (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    is_code VARCHAR(50) NOT NULL,
    standard_title VARCHAR(255) NOT NULL,
    description TEXT,
    estimated_cost_min NUMERIC(12, 2),
    estimated_cost_max NUMERIC(12, 2),
    duration_days_min INT,
    duration_days_max INT,
    key_tests TEXT[],
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Hallmarking Info
CREATE TABLE IF NOT EXISTS hallmarking_info (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    category VARCHAR(50) NOT NULL, -- 'gold', 'silver'
    grade VARCHAR(20) NOT NULL,
    fineness VARCHAR(10) NOT NULL,
    description TEXT,
    is_mandatory BOOLEAN DEFAULT true,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Complaint Types
CREATE TABLE IF NOT EXISTS complaint_types (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    type_code VARCHAR(50) UNIQUE NOT NULL,
    type_name VARCHAR(255) NOT NULL,
    description TEXT,
    evidence_required TEXT[],
    process_steps JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- ===========================================
-- Indexes
-- ===========================================
CREATE INDEX IF NOT EXISTS idx_testing_labs_city_state ON testing_labs(city, state);
CREATE INDEX IF NOT EXISTS idx_testing_labs_is_codes ON testing_labs USING GIN(is_codes_covered);
CREATE INDEX IF NOT EXISTS idx_testing_labs_nabl ON testing_labs(nabl_accredited, nabl_status);
CREATE INDEX IF NOT EXISTS idx_testing_labs_bis ON testing_labs(bis_recognized);

CREATE INDEX IF NOT EXISTS idx_qco_products_hsn ON qco_products(hsn_code);
CREATE INDEX IF NOT EXISTS idx_qco_products_scheme ON qco_products(scheme);
CREATE INDEX IF NOT EXISTS idx_qco_products_is_codes ON qco_products USING GIN(applicable_is_codes);
CREATE INDEX IF NOT EXISTS idx_qco_products_mandatory ON qco_products(mandatory);

CREATE INDEX IF NOT EXISTS idx_certification_fees_scheme ON certification_fees(scheme);
CREATE INDEX IF NOT EXISTS idx_lab_testing_estimates_is_code ON lab_testing_estimates(is_code);
CREATE INDEX IF NOT EXISTS idx_hallmarking_info_category ON hallmarking_info(category);
CREATE INDEX IF NOT EXISTS idx_complaint_types_code ON complaint_types(type_code);

-- ===========================================
-- Triggers for updated_at
-- ===========================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_testing_labs_updated_at BEFORE UPDATE ON testing_labs FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_qco_products_updated_at BEFORE UPDATE ON qco_products FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_certification_fees_updated_at BEFORE UPDATE ON certification_fees FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_lab_testing_estimates_updated_at BEFORE UPDATE ON lab_testing_estimates FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_hallmarking_info_updated_at BEFORE UPDATE ON hallmarking_info FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
CREATE TRIGGER update_complaint_types_updated_at BEFORE UPDATE ON complaint_types FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- ===========================================
-- Sample Data Inserts (will be populated by ingestion script)
-- ===========================================
-- This script creates the schema; data is loaded via Python ingestion script