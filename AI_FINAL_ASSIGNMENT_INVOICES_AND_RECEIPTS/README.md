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

## How to run (Google Colab)
1. Open `Invoice_Project_Colab.ipynb` in Colab and choose **Runtime, Run all**.
2. When asked, upload the three CSV files.
3. Open the `trycloudflare.com` link printed by the last cell.

## How to run (your own computer)
1. `pip install -r requirements.txt`
2. Run all notebook cells up to section 8 (the later sections are for Colab). This creates the model and result files.
3. `streamlit run app.py`

## Method
The data has 1,414 rows, or 1,413 after removing one duplicate. Regular expressions extract the header fields, totals and line items. Each invoice is compared with its own ground truth. A Random Forest and a neural network (`MLPClassifier`) predict which items need review, with training and test sets split by invoice and compared against a majority-class baseline.

## Results
| Measure | Result |
|---|---|
| Invoice number and date | 100% |
| Invoice total | 97.8% |
| Item quantity | 99.0% |
| Item gross price | 93.8% |
| Descriptions at least 90% similar | 60.9% |
| Random Forest F1 (needs review) | 0.921 |
| Neural network F1 (needs review) | 0.899 |

## Limitations
- The parsing rules were designed on this dataset's single layout and were not tested on other layouts.
- Some ground-truth records hold the net amount instead of the gross amount.
- Wrapped item descriptions cannot always be rebuilt.
- Model scores come from one train/test split.
