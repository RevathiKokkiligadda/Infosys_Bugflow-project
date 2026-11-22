-- Milestone 2, Day 1 (part 2): type-specific fields for Enhancement and Technical Debt.
-- Bug fields (steps, expected/actual result) and Feature Request business impact already exist.
ALTER TABLE issues ADD COLUMN IF NOT EXISTS expected_benefit TEXT;
ALTER TABLE issues ADD COLUMN IF NOT EXISTS acceptance_criteria TEXT;
ALTER TABLE issues ADD COLUMN IF NOT EXISTS debt_reason TEXT;
ALTER TABLE issues ADD COLUMN IF NOT EXISTS debt_impact TEXT;
