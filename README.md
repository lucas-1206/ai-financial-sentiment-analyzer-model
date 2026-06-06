# AI Financial Sentiment & Earnings Risk Analyzer

A financial NLP dashboard that classifies sentiment, tracks earnings-call tone, and extracts risk themes from transcript text.

![Dashboard screenshot](docs/screenshots/dashboard-home.png)

## What This Does

- Trains a financial sentiment model on the original Financial PhraseBank dataset.
- Classifies sentences as `positive`, `neutral`, or `negative`.
- Runs sentiment analysis on full earnings transcripts.
- Tracks quarter-over-quarter tone changes by company.
- Flags large positive or negative tone shifts.
- Extracts risk themes, guidance signals, key metrics, and executive summaries.
- Serves the analysis through a Flask API.
- Displays the results in a polished React dashboard with model cards, metrics, charts, and comparison views.

## Dataset

The sentiment model is trained on **Financial PhraseBank**, specifically the original 50% agreement file from Malo/Takala et al.

The sample earnings transcripts in `backend/data/` are used for inference and dashboard demos. They are not part of the training set.

Training data used here:

| Item | Value |
| --- | --- |
| Source file | `backend/data/Sentences_50Agree.txt` |
| Processed file | `backend/data/processed_phrasebank.csv` |
| Rows | 4,840 |
| Labels | `positive`, `neutral`, `negative` |
| Negative rows | 604 |
| Neutral rows | 2,873 |
| Positive rows | 1,363 |

Dataset references:

- [Financial PhraseBank on Hugging Face](https://huggingface.co/datasets/takala/financial_phrasebank)
- [Original Aalto publication](https://research.aalto.fi/en/publications/gold-standard-for-topic-specific-sentiment-analysis-of-economic-t/)

Current-market analysis would require live transcript/news ingestion for inference, or a newer labeled financial text dataset for retraining.

## Screenshots

| Dashboard | Company Detail |
| --- | --- |
| ![Dashboard](docs/screenshots/dashboard-home.png) | ![Company detail](docs/screenshots/company-detail.png) |

| Compare | Analyze |
| --- | --- |
| ![Compare](docs/screenshots/compare.png) | ![Analyze](docs/screenshots/analyze.png) |

## Tech Stack

Backend:

| Tool | Version |
| --- | --- |
| Python | 3.14.3 |
| pandas | 3.0.3 |
| numpy | 2.4.6 |
| scikit-learn | 1.8.0 |
| NLTK | 3.9.4 |
| Flask | 3.1.3 |
| OpenAI Python SDK | 2.37.0 |
| requests | 2.34.2 |
| joblib | 1.5.3 |
| pydantic | 2.13.4 |
| matplotlib | 3.10.9 |
| seaborn | 0.13.2 |

Frontend:

| Tool | Version |
| --- | --- |
| React | 19.2.6 |
| Vite | 8.0.13 |
| Tailwind CSS | 4.3.0 |
| Recharts | 3.8.1 |
| lucide-react | 1.16.0 |

## Architecture

```text
Financial PhraseBank
        |
        v
Preprocessing
        |
        v
TF-IDF features
        |
        v
Linear SVM sentiment model
        |
        v
SentimentAnalyzer
        |
        +--------------------+
        |                    |
        v                    v
Tone tracking          Risk extraction
        |                    |
        +---------+----------+
                  |
                  v
              Flask API
                  |
                  v
            React dashboard
```

## Setup

Clone the project, then create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Install the frontend:

```powershell
cd frontend
npm.cmd install
```

Run the backend from the project root:

```powershell
.\.venv\Scripts\python.exe backend\src\api.py
```

Run the frontend in a second terminal:

```powershell
cd frontend
npm.cmd start
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173).

## OpenAI API Key

OpenAI is optional. The dashboard still runs without a key, but risk extraction uses a local keyword fallback.

To use OpenAI risk extraction:

```powershell
Copy-Item .env.example .env
notepad .env
```

Then set:

```text
OPENAI_API_KEY=your_real_key_here
```

The `.env` file is local-only and ignored by git.

## Training From Scratch

Run preprocessing:

```powershell
.\.venv\Scripts\python.exe backend\src\test_preprocessing.py
```

Check feature engineering:

```powershell
.\.venv\Scripts\python.exe backend\src\test_feature_engineering.py
```

Open the training notebook:

```powershell
.\.venv\Scripts\jupyter.exe notebook backend\notebooks\model_training.ipynb
```

Run the notebook top to bottom. It trains multiple models, compares them, tunes the best one, and saves the final artifacts in `backend/models/`.

Saved model files:

- `best_sentiment_model.joblib`
- `tfidf_vectorizer.joblib`
- `tuned_sentiment_pipeline.joblib`
- `sentiment_label_order.joblib`

## Model Results

Best untuned model by macro F1:

| Model | Accuracy | Macro F1 |
| --- | ---: | ---: |
| Linear SVM | 0.7500 | 0.6858 |
| Random Forest | 0.7583 | 0.6726 |
| Logistic Regression | 0.7490 | 0.6642 |
| Multinomial Naive Bayes | 0.7035 | 0.5458 |

Tuned GridSearchCV pipeline:

| Metric | Score |
| --- | ---: |
| Accuracy | 0.7521 |
| Macro F1 | 0.7006 |

Per-class tuned model results:

| Sentiment | Precision | Recall | F1 |
| --- | ---: | ---: | ---: |
| Negative | 0.63 | 0.64 | 0.63 |
| Neutral | 0.80 | 0.85 | 0.82 |
| Positive | 0.69 | 0.61 | 0.65 |

5-fold cross-validation accuracy:

| Metric | Value |
| --- | ---: |
| Mean | 0.6837 |
| Standard deviation | 0.0211 |

OpenAI baseline:

- Optional because it requires `OPENAI_API_KEY`.
- The notebook skips OpenAI calls if no key is set.
- Local tuned model accuracy on the 100-row sample: 0.7400.

## Add New Transcripts

Add transcript files to `backend/data/` using this pattern:

```text
TICKER_Q#_YYYY.txt
```

Example:

```text
AMD_Q2_2026.txt
```

Use this format:

```text
Company Name: Advanced Micro Devices, Inc.
Ticker: AMD
Date: 2026-07-28
Quarter: Q2 2026

Prepared Remarks
Paste prepared remarks here.

Q&A
Paste analyst and management Q&A here.
```

Restart the Flask API after adding a transcript. The `/companies` endpoint discovers matching files automatically.

## API

Base URL:

```text
http://127.0.0.1:5000
```

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/health` | Check that the API is running |
| GET | `/companies` | List companies with local transcript data |
| GET | `/company/<ticker>/sentiment` | Get historical sentiment and latest sentence predictions |
| GET | `/company/<ticker>/risks` | Get latest-quarter risk themes and summary |
| GET | `/compare?companies=AAPL,MSFT` | Compare two companies across quarters |
| POST | `/predict` | Predict one sentence |
| POST | `/analyze` | Analyze raw transcript text |

Single-sentence prediction:

```powershell
$body = @{ text = "Revenue exceeded expectations by 15% this quarter" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:5000/predict" -ContentType "application/json" -Body $body
```

Transcript analysis:

```powershell
$body = @{
  transcript_text = "Revenue improved this quarter. Management warned about regulatory uncertainty."
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:5000/analyze" -ContentType "application/json" -Body $body
```

## Future Work

- Live earnings transcript and press release ingestion
- A newer labeled financial sentiment dataset for retraining
- FinBERT or another finance-specific transformer baseline
- Confidence calibration
- Persistent storage for analysis history
- Authentication and deployment
