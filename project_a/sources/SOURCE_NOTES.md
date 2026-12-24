# Project A source notes

Retrieved 24 Dec 2026. Expected tax values must follow these sources, not blogs.

## Official sources used for FY 2024-25 (AY 2025-26)

1. Income Tax Department, *Returns Applicable for Salaried Individuals for AY 2025-26*
   https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-3
   Page reviewed 02 Mar 2026. Used for old and new slabs by age, surcharge bands, 87A notes, cess, section 24(b), 80C, 80CCD(1B), 80D.

2. Finance (No. 2) Act, 2024, section 37, substitution of section 115BAC(1A)
   https://wm.incometaxindia.gov.in/w/section-37-113
   AY 2025-26 new-regime slabs: nil to 3,00,000; 5% to 7,00,000; 10% to 10,00,000; 15% to 12,00,000; 20% to 15,00,000; 30% above.

3. CBDT Circular No. 3/2025, TDS on salaries for FY 2024-25
   https://www.incometaxindia.gov.in/documents/20117/6507196/Circular-no-03-2025.pdf
   Used for section 87A proviso under section 115BAC: rebate up to 25,000 if total income does not exceed 7,00,000, and marginal relief where income exceeds 7,00,000.

4. Finance (No. 2) Bill, 2024 memorandum
   https://www.indiabudget.gov.in/budget2024-25/doc/memo.pdf
   Standard deduction under section 16(ia) is 75,000 where tax is computed under section 115BAC(1A), otherwise 50,000. Applies to AY 2025-26.

5. Income-tax Rules, Rule 2A, HRA limits
   https://wm.incometaxindia.gov.in/w/rule-2a-1
   Least of actual HRA, rent minus one-tenth of salary, and 50% of salary in Bombay, Calcutta, Delhi or Madras, otherwise 40%.

6. Sections 288A and 288B, Income-tax Act, 1961
   https://wm.incometaxindia.gov.in/w/section-288a-62
   https://wm.incometaxindia.gov.in/w/section-288b-58
   Total income and amount payable are rounded to the nearest multiple of ten rupees. Paise are ignored first.

7. Official calculator
   https://eportal.incometax.gov.in/iec/foservices/#/TaxCalc/calculator
   Select Income Tax Act 1961 and assessment year 2025-26. The default view on 24 Dec 2026 opened on the Income Tax Act 2025 and tax year 2026-27, which is outside this assignment year.

## Scope choices frozen for the engine

- Salary income only.
- HRA salary base is basic pay plus dearness allowance treated as forming part of retirement benefits, plus turnover commission when supplied.
- Rule 2A metro cities for this year: Delhi, Mumbai, Kolkata, Chennai. Aliases Bombay, Calcutta and Madras are accepted.
- Section 80CCD(2), employer NPS, is outside the assignment list. A non-zero employer NPS amount is rejected so the engine does not apply a silent wrong cap.
- Professional tax under section 16(iii) is outside the assignment list and is not deducted.
- Senior-citizen and super-senior old-regime slabs follow the AY 2025-26 salaried help page, which states those rates for a resident or non-resident individual of that age. Section 87A remains limited to a resident individual.
- Self-occupied home-loan interest is allowed only in the old regime. Purchase or construction on or after 1 Apr 1999 is capped at 2,00,000. Repair, or a loan before 1 Apr 1999, is capped at 30,000.
- House-property loss that exceeds salary is floored at zero total income. Carry-forward is outside this salary service.

## Official calculator checks, 24 Dec 2026

Checked on the e-filing Basic Calculator with Income Tax Act 1961 and AY 2025-26. 33 readings are stored in `project_a/tests/official_calculator_ay2025_26.json`.

Where the displayed tax is a multiple of ten and no marginal relief is in play, the engine matches the calculator. The calculator differs from the Act in three ways observed on that page:

- It truncates paise and does not apply section 288B nearest-ten rounding. Example: resident taxable income 5,00,010, old regime, calculator 13,002; section 288B gives 13,000.
- It does not apply section 87A marginal relief just above new-regime taxable income of 7,00,000. Example: taxable income 7,10,000, calculator new-regime tax 21,840; the proviso limits tax before cess to 10,000, and cess then makes 10,400.
- Surcharge marginal relief matched the calculator just above 50,00,000, and did not appear in the calculator just above 1 crore, 2 crore, or 5 crore. The engine applies marginal relief at each surcharge threshold.

## Official sources used for FY 2025-26 (AY 2026-27)

Retrieved 24 Dec 2026. The engine still applies the Income-tax Act, 1961 section numbers used by the year pack.

1. Income Tax Department, tax rates page, new-regime table for Financial Year 2025-26
   https://wm.incometaxindia.gov.in/w/%E2%80%8Btax-rates-2
   New-regime slabs: nil to 4,00,000; 5% to 8,00,000; 10% to 12,00,000; 15% to 16,00,000; 20% to 20,00,000; 25% to 24,00,000; 30% above. New-regime surcharge remains capped at 25%.

2. Income Tax Department, resident benefits, section 87A for AY 2026-27
   https://www.incometaxindia.gov.in/w/resident-benefits-allowable
   Resident individual under section 115BAC(1A): rebate up to 60,000 if total income does not exceed 12,00,000. Marginal relief applies when income exceeds 12,00,000 and tax exceeds the excess over 12,00,000. Old-regime 87A stays at 12,500 up to 5,00,000.

3. Income Tax Department, threshold limits and section 16(ia), AY 2026-27
   https://www.incometaxindia.gov.in/w/threshold-limits-under-income-tax-act
   Standard deduction remains up to 50,000 in the old regime and up to 75,000 under section 115BAC.

4. Income Tax Department, individual benefits, AY 2026-27
   https://wm.incometaxindia.gov.in/w/individual-and-huf-benefits-allowable
   Old-regime senior and super-senior exemption limits are unchanged: 3,00,000 and 5,00,000.

Unchanged for this salary scope: HRA Rule 2A, 80C, 80CCD(1B), 80D, self-occupied 24(b), cess at 4%, and sections 288A and 288B. The FY 2025-26 change is confined to `project_a/rules/fy2025_26.yaml` and the matching rule-text extract. `compute.py` was not edited for the new year.

## Help-page discrepancy recorded

The AY 2025-26 help page says the new-regime rebate is up to Rs 20,000. Circular 3/2025 states the statutory cap of Rs 25,000. Under the AY 2025-26 slabs, tax on total income of Rs 7,00,000 is Rs 20,000, so both figures produce a nil liability at or below Rs 7,00,000. The engine uses the Circular 3/2025 statutory text and the marginal-relief proviso.
