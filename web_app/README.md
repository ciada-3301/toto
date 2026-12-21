# Toto Language Translation Agent (Universal Web Application)

A dedicated Next.js application for real-time translation and morphological analysis of the endangered **Toto** language.

Powered by Nemotron 3 Super (Ollama Cloud) with in-context agentic reasoning and Toto Unicode 14.0 script transliteration.

## Features
- **In-Context Linguistic Knowledge Base**: Embedded SOV syntax, pronominal & case suffix systems, tense/aspect morphemes, and curated 367+ parallel lexicon records.
- **Native Toto Script**: Automatic Unicode 14.0 transliteration (Google Fonts *Noto Serif Toto*).
- **Interlinear Gloss & Linguistic Notes**: Grammatical breakdown and morphemic analysis.
- **Collapsible Model Reasoning**: Inspect internal Chain-of-Thought reasoning.
- **Zero-Config Vercel Deployment**: Built with Next.js 14 App Router for sub-100ms global cold starts.

## Local Development
```bash
npm install
npm run dev
```
Open [http://localhost:3000](http://localhost:3000).

## Vercel Deployment
1. Initialize git and push to GitHub:
   ```bash
   git init
   git add .
   git commit -m "Initial commit of Toto Next.js web application"
   git branch -M main
   git remote add origin https://github.com/<your-username>/<your-repo-name>.git
   git push -u origin main
   ```
2. Import repository in [Vercel](https://vercel.com) and click **Deploy**.
