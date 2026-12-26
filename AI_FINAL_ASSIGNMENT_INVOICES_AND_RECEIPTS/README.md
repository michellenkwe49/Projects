# Smart Invoice and Receipt Analyzer

Extracts structured data from invoice OCR text, measures how accurate the extraction is, and flags line items that may need manual review.

The OCR text is supplied with the dataset. This project parses that text and does not perform OCR on images.

## Files
| File | Purpose |
|---|---|
| `Invoice_Project_Colab.ipynb` | Cleaning, EDA, parsing, evaluation and model training |
| `invoice_parser.py` | Parsing rules used by the app (same as the notebook) |
| `app.py` | Streamlit dashboard: overview, invoice browser, review queue, checking pasted text, model results |
| `batch1_1.csv`, `batch1_2.csv`, `batch1_3.csv` | Input data: file name, ground-truth JSON and OCR text |
| `review_model.pkl`, `model_metrics.csv`, `item_evaluation.csv` | Created by the notebook and read by the app |

## How to run (Google Colab)
1. Open `Invoice_Project_Colab.ipynb` in Colab and choose **Runtime, Run all**.
2. When asked, upload the three CSV files.
3. Open the `trycloudflare.com` link printed by the last cell.

## How to run (your own computer)
1. `pip install -r requirements.txt` (and `pip install jupyter` to open the notebook)
2. Run all notebook cells up to section 8 (the later sections are for Colab). This creates `review_model.pkl`, `model_metrics.csv` and `item_evaluation.csv`.
3. `streamlit run app.py`

## Method
The data has 1,414 rows, or 1,413 after removing one duplicate. Regular expressions extract the header fields, totals and line items. Damaged OCR numbers (for example `7 920,00` read as `920,00`) are repaired with the invoice arithmetic: quantity x net price = net worth, and net worth x (1 + VAT) = gross worth. Each invoice is compared with its own ground truth. A Random Forest and a neural network (`MLPClassifier`) predict which line items need review, with training and test sets split by invoice and compared against a majority-class baseline.

## Results
| Measure | Result |
|---|---|
| Invoice number and date | 100% |
| Invoice total | 98.0% (100% when net-valued ground-truth labels are accepted) |
| Item quantity | 100% |
| Item gross price | 95.7% (99.7% when net-valued ground-truth labels are accepted) |
| Line items found | 5,600 of 5,600 |
| Descriptions at least 90% similar | 61.3% |
| Random Forest F1 (needs review) | 0.933 |
| Neural network F1 (needs review) | 0.907 |

The arithmetic repair raised item gross price accuracy from 93.8% to 95.7% and recovered the 26 line items the first version of the parser dropped.

## Limitations
- The parsing rules were designed on this dataset's single layout and were not tested on other layouts.
- Some ground-truth records hold the net amount instead of the gross amount (4% of item prices, 2% of totals). They are measured separately in the notebook.
- Wrapped item descriptions cannot always be rebuilt. Because of this, the review label (wrong quantity, wrong price, or description less than 90% similar) is dominated by description problems, and about 4 in 10 items are flagged.
- Model scores come from one train/test split.
