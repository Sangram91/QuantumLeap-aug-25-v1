# QuantumLeap/config.py
import datetime

# --- FYERS API CREDENTIALS ---
FYERS_CLIENT_ID = "-100" # This is your App ID
FYERS_SECRET_KEY = ""
REDIRECT_URI = "http://127.0.0.1:5000/auth" # This is not used in silent login but good to keep

# --- TRADING PARAMETERS ---
SYMBOLS_TO_TRACK = ["NSE:SBIN-EQ"] 

# --- RL AGENT & ENVIRONMENT PARAMETERS ---
LOOK_BACK_WINDOW = 50
INITIAL_BALANCE = 1000000
TRANSACTION_COST_PCT = 0.001
HOLD_PENALTY = -0.0001

# --- TRAINING CONFIGURATION ---
TRAINING_TIMESTEPS = 75000 
HISTORY_RESOLUTION = "D"
HISTORY_START_DATE = (datetime.date.today() - datetime.timedelta(days=200)).strftime("%Y-%m-%d")
HISTORY_END_DATE = datetime.date.today().strftime("%Y-%m-%d")

# --- MODEL STORAGE ---
MODEL_DIR = "models"
MODEL_FILENAME = "quantum_leap_agent_v1.zip"