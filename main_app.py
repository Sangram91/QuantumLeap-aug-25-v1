# QuantumLeap/main_app.py
import logging
import sys
import os
import asyncio
import json
import argparse
import threading
import time
from quart import Quart, render_template, websocket, redirect, url_for, request
from hypercorn.config import Config
from hypercorn.asyncio import serve
import pytz
from datetime import datetime
from queue import Queue, Empty
import numpy as np

import config
from fyers_api_handler import FyersAPIHandler
from rl_agent import RLAgent
import data_handler
from paper_trader import PaperTrader

# --- LOGGING SETUP ---
if not os.path.exists('logs'): os.makedirs('logs')
log_file_path = os.path.join('logs', 'quantum_leap_run.log')
log_format = '%(asctime)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(funcName)s() - %(message)s'
if os.path.exists(log_file_path): 
    try: os.remove(log_file_path)
    except PermissionError: print(f"Warning: Could not remove log file {log_file_path}.")
logging.basicConfig(level=logging.INFO, format=log_format, handlers=[logging.FileHandler(log_file_path), logging.StreamHandler(sys.stdout)])
logging.info("--- QuantumLeap Platform Bootstrap ---")

# --- SHARED OBJECTS & STATE ---
auth_lock = threading.Lock(); auth_code_received = threading.Event(); auth_code_value = None
event_queue = Queue()
paper_trader = PaperTrader()
current_market_prices = {}

shared_state = {
    "fyers_connected": False, "current_action": "STANDBY", "ui_logs": [],
    "scanning_symbol": "N/A", "ai_recommendation": "N/A", "portfolio": {}
}
shutdown_event = asyncio.Event()
app = Quart(__name__, static_folder="static")
connected_websockets = set()

# --- HELPER FUNCTIONS FOR UI UPDATES ---
def log_ui(message):
    logging.info(f"[UI_LOG] {message}")
    event_queue.put({"type": "log", "data": message})

def update_connection_status(is_connected):
    event_queue.put({"type": "connection", "data": is_connected})

def update_scan_status(symbol):
    event_queue.put({"type": "scan", "data": symbol})

def update_recommendation(recommendation):
    event_queue.put({"type": "recommendation", "data": recommendation})

def is_market_open():
    tz = pytz.timezone('Asia/Kolkata')
    now = datetime.now(tz)
    market_open = now.replace(hour=9, minute=15, second=0, microsecond=0)
    market_close = now.replace(hour=15, minute=30, second=0, microsecond=0)
    return market_open <= now <= market_close and now.weekday() < 5

# --- WEB SERVER & ASYNC FUNCTIONS ---
@app.route('/')
async def dashboard():
    return await render_template('trading_dashboard.html')

@app.route('/auth')
async def auth():
    global auth_code_value
    code = request.args.get('auth_code')
    if code:
        with auth_lock: auth_code_value = code
        auth_code_received.set()
    else: log_ui("Auth callback received without code.")
    return redirect(url_for('dashboard'))

@app.route('/paper/buy', methods=['POST'])
async def paper_buy():
    data = await request.json
    symbol = data.get('symbol')
    price = current_market_prices.get(symbol)
    if symbol and price:
        if paper_trader.execute_buy(symbol, 1, price):
            log_ui(f"Manual Paper BUY for {symbol} executed.")
            return {"status": "success"}
    return {"status": "error", "message": "Could not execute paper buy."}, 400

@app.route('/paper/sell', methods=['POST'])
async def paper_sell():
    data = await request.json
    symbol = data.get('symbol')
    price = current_market_prices.get(symbol)
    if symbol and price:
        if paper_trader.execute_sell(symbol, 1, price):
            log_ui(f"Manual Paper SELL for {symbol} executed.")
            return {"status": "success"}
    return {"status": "error", "message": "Could not execute paper sell."}, 400

@app.route('/static/<path:path>')
async def send_static(path):
    return await send_from_directory(app.static_folder, path)

@app.websocket('/ws')
async def ws():
    logging.info("Dashboard client connected.")
    ws_client = websocket._get_current_object()
    connected_websockets.add(ws_client)
    try:
        while True: await ws_client.receive()
    finally:
        logging.info("Dashboard client disconnected.")
        connected_websockets.remove(ws_client)

async def broadcast_state():
    while not shutdown_event.is_set():
        try:
            while not event_queue.empty():
                try:
                    event = event_queue.get_nowait()
                    if event["type"] == "log":
                        shared_state["ui_logs"].insert(0, event["data"])
                    elif event["type"] == "connection":
                        shared_state["fyers_connected"] = event["data"]
                    elif event["type"] == "scan":
                        shared_state["scanning_symbol"] = event["data"]
                    elif event["type"] == "recommendation":
                        shared_state["ai_recommendation"] = event["data"]
                except Empty: break
            
            shared_state["portfolio"] = paper_trader.get_portfolio_status(current_market_prices)

            if connected_websockets:
                state_snapshot = json.dumps(shared_state, default=str)
                await asyncio.gather(*[client.send(state_snapshot) for client in connected_websockets], return_exceptions=True)
            
            await asyncio.sleep(1)
        except asyncio.CancelledError: break
        except Exception: logging.critical("FATAL: broadcast_state loop crashed!", exc_info=True); await asyncio.sleep(5)

# --- MAIN BLOCKING LOGIC ---
def run_live_trading_blocking():
    log_ui("[CORE] QuantumLeap Live Trading Mode Initialized.")
    agent = RLAgent();
    if not agent.load_model(): log_ui("FATAL: AI model not found. Please run in 'train' mode first."); return

    fyers_handler = FyersAPIHandler(log_ui, update_connection_status, auth_code_received, auth_lock, lambda: auth_code_value)
    if not fyers_handler.authenticate(): log_ui("FATAL: Authentication failed."); return

    symbols_to_monitor = data_handler.get_nifty50_symbols()
    historical_data_map = agent._fetch_all_historical_data(fyers_handler.fyers, symbols_to_monitor)
    if not historical_data_map: log_ui("FATAL: Could not fetch initial data."); return

    log_ui(f"[CORE] AI analysis loop starting for {len(symbols_to_monitor)} stocks...")
    
    while not shutdown_event.is_set():
        if is_market_open():
            log_ui("Scanning Nifty 50 for opportunities...")
            recommendation_made_this_cycle = False
            for symbol in symbols_to_monitor:
                update_scan_status(symbol)
                df = historical_data_map.get(symbol)
                if df is None or len(df) < config.LOOK_BACK_WINDOW: continue
                
                latest_price = df['close'].iloc[-1]
                current_market_prices[symbol] = latest_price

                frame = df.iloc[-config.LOOK_BACK_WINDOW:]
                temp_env_features = ['close', 'MACD_12_26_9', 'RSI_14', 'bbl_20_2.0', 'bbu_20_2.0', 'pe_ratio', 'sentiment']
                obs_features = frame[temp_env_features].values.flatten()
                
                portfolio_state = list(paper_trader.positions.get(s, {}).get('quantity', 0) for s in symbols_to_monitor)
                observation = np.append(obs_features, np.append(portfolio_state, paper_trader.balance)).astype(np.float32)
                action = agent.predict(observation)

                if action > 0:
                    stock_index = (action - 1) // 2
                    buy_or_sell = "BUY" if (action - 1) % 2 == 0 else "SELL"
                    symbol_to_act = symbols_to_monitor[stock_index]
                    
                    if symbol_to_act == symbol:
                        if buy_or_sell == "BUY" and paper_trader.positions.get(symbol, {}).get('quantity', 0) > 0:
                            continue
                        if buy_or_sell == "SELL" and paper_trader.positions.get(symbol, {}).get('quantity', 0) == 0:
                            continue

                        recommendation = {"signal": buy_or_sell, "symbol": symbol, "price": latest_price}
                        update_recommendation(recommendation)
                        log_ui(f"AI Recommendation: {buy_or_sell} {symbol} at {latest_price}")
                        recommendation_made_this_cycle = True
                
                time.sleep(0.1)
            
            if not recommendation_made_this_cycle:
                update_recommendation("N/A")
            
            update_scan_status("Cycle Complete")
            log_ui("Scan complete. Waiting for next cycle...")
            time.sleep(60)
        else:
            update_scan_status("Market Closed"); update_recommendation("N/A")
            log_ui("Market is closed. Standing by...")
            time.sleep(60)

def train_logic_blocking():
    log_ui("Starting AI Model Training..."); 
    fyers_handler = FyersAPIHandler(log_ui, update_connection_status, auth_code_received, auth_lock, lambda: auth_code_value)
    if not fyers_handler.authenticate(): log_ui("FATAL: Authentication failed."); return
    agent = RLAgent(); agent.train(fyers_handler.fyers); log_ui("Training finished successfully.")

async def main():
    parser = argparse.ArgumentParser(description="QuantumLeap AI Trading Platform"); parser.add_argument('--mode', type=str, default='trade', choices=['train', 'trade'])
    args = parser.parse_args()
    hypercorn_config = Config(); hypercorn_config.bind = ["0.0.0.0:5000"]
    server_task = asyncio.create_task(serve(app, hypercorn_config, shutdown_trigger=shutdown_event.wait))
    broadcast_task = asyncio.create_task(broadcast_state())
    log_ui(f"Dashboard available at http://localhost:5000")
    loop = asyncio.get_running_loop()
    if args.mode == 'train': logic_task = loop.run_in_executor(None, train_logic_blocking)
    else: logic_task = loop.run_in_executor(None, run_live_trading_blocking)
    try: await logic_task
    except asyncio.CancelledError: pass
    finally: log_ui("Main logic finished."); shutdown_event.set(); broadcast_task.cancel(); server_task.cancel()

if __name__ == "__main__":
    try: asyncio.run(main())
    except KeyboardInterrupt: logging.info("\n[EXIT] User requested shutdown.")
    finally: logging.info("Application shutdown complete.")