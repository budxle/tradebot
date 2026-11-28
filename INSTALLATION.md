# Installation Guide - GoldTrader AI

This guide explains how to install and run GoldTrader AI on macOS from scratch.

---

## 📋 Prerequisites
- Python 3.11 or higher
- Node.js 18+ and npm
- MetaTrader 5 Terminal (running on Windows natively or via Wine/CrossOver on macOS, or use the built-in simulation fallback mode for development).

---

## 🚀 Step-by-Step Installation

### 1. Clone or Open the Project
Navigate to the project directory:
```bash
cd /Users/ale/Desktop/alexxx
```

### 2. Configure Environment Variables
Copy the example environment file and configure your API keys and MT5 demo credentials:
```bash
cp .env.example .env
```
Edit `.env` and fill in your `ANTHROPIC_API_KEY` (optional, fallback quantitative analysis is active if missing) and MT5 details if connecting to a real broker terminal.

### 3. Setup Backend (Python FastAPI)
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

To run the backend server:
```bash
python server.py
```
The API will be available at `http://localhost:8000`. API documentation (Swagger) is available at `http://localhost:8000/docs`.

### 4. Setup Frontend (Next.js Dashboard)
Open a new terminal window and navigate to the frontend directory:
```bash
cd frontend
npm install
npm run dev
```
The dashboard will be available at `http://localhost:3000`.

---

## 🧪 Running Tests
To run backend unit and integration tests:
```bash
PYTHONPATH=. python3 backend/tests/test_stdlib.py
```
