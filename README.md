# TruthLens — AI-Powered Fact Checking

**TruthLens** is an AI-assisted fact-checking platform developed for the **Nuit de l'Info 2026** challenge, *« Info ou intox ? »*, proposed by A2TS.

Its goal is to help users evaluate the reliability of information by extracting claims, retrieving relevant evidence, comparing sources, and explaining findings.

## 🌐 Project Access

**Live Frontend:** https://truth-lens-indol-six.vercel.app

**Backend:** Available locally. Public backend deployment is not currently available.

> The frontend is deployed on Vercel. The complete analysis workflow requires the FastAPI backend to be running locally.

## ✨ Features

- Multilingual analysis: English, French, and Modern Standard Arabic.
- Factual claim extraction.
- Context and entity enrichment.
- Evidence retrieval and source comparison.
- Multi-factor evidence scoring.
- AI-assisted explanations.
- Interactive 3D globe and immersive investigation environments.
- Explicit handling of uncertainty and insufficient evidence.

## 🧠 How It Works

1. User submits a statement or article.
2. Text preprocessing and multilingual analysis.
3. Factual claim extraction.
4. Entity and context enrichment.
5. Evidence retrieval.
6. Supporting and contradicting evidence comparison.
7. Evidence scoring.
8. Explanation generation.

The 3D journey visualizes the investigation; it does not determine whether a claim is true or false.

## 🛠️ Technology Stack

**Frontend:** React, Vite, Three.js

**Backend:** Python, FastAPI

**AI and Retrieval:** Multilingual text processing, claim extraction, external search integration, evidence scoring, AI-assisted explanations.

## 🚀 Run Locally

### Requirements
- Node.js and npm
- Python 3

### Clone the repository

```bash
git clone https://github.com/balkiscain/TruthLens.git
cd TruthLens
```

### Start the backend

```bash
cd backend
python -m venv .venv
```

Activate the environment on Windows:

```bash
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the API:

```bash
uvicorn app.main:app --reload --port 8000
```

### Start the frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Frontend development URL: `http://localhost:5173`

## 🔐 Environment Variables

Configure API credentials using the provided `.env.example` files where applicable. Never commit secrets or API keys.

## 🎥 Demonstration

Demo video: To be added.

## 📊 Presentation

Presentation slides: To be added.

## ⚠️ Limitations

- Results depend on the quality and availability of retrieved sources.
- Lack of evidence does not automatically mean a claim is false.
- Evidence scores are not calibrated probabilities.
- AI-generated explanations may require human verification.

## 👥 Team

Developed for Nuit de l'Info 2026.

## 📄 License

Developed as part of the Nuit de l'Info 2026 competition.
