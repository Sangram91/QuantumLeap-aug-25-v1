# QuantumLeap/rl_agent.py
import logging
import os
import pandas as pd
from stable_baselines3 import PPO
import time

from trading_environment import TradingEnvironment
import config
import data_handler

log = logging.getLogger(__name__)

class RLAgent:
    def __init__(self):
        log.info("Initializing QuantumLeap RL Agent.")
        self.model_path = os.path.join(config.MODEL_DIR, config.MODEL_FILENAME)
        os.makedirs(config.MODEL_DIR, exist_ok=True)
        self.model = None

    def _fetch_all_historical_data(self, fyers_handler, symbols):
        log.info(f"Fetching historical data for {len(symbols)} symbols...")
        all_data = {}
        for symbol in symbols:
            try:
                data_query = { "symbol": symbol, "resolution": config.HISTORY_RESOLUTION, "date_format": "1", "range_from": config.HISTORY_START_DATE, "range_to": config.HISTORY_END_DATE, "cont_flag": "1" }
                response = fyers_handler.history(data=data_query)

                if response.get("s") != "ok":
                    log.error(f"API Error for {symbol}: {response.get('message')}")
                    continue

                df = pd.DataFrame(response['candles'], columns=['date', 'open', 'high', 'low', 'close', 'volume'])
                df['date'] = pd.to_datetime(df['date'], unit='s').dt.date
                
                df['pe_ratio'] = data_handler.get_financial_data(symbol)['pe_ratio']
                df['sentiment'] = data_handler.get_news_sentiment(symbol)
                
                processed_df = data_handler.process_dataframe_for_analysis(df)
                if processed_df is not None and not processed_df.empty:
                    all_data[symbol] = processed_df
                
                time.sleep(0.3)
            except Exception as e:
                log.critical(f"Exception fetching data for {symbol}: {e}", exc_info=True)
        log.info(f"Successfully processed data for {len(all_data)} symbols.")
        return all_data

    def train(self, fyers_handler):
        log.info("Starting advanced agent training process...")
        symbols = data_handler.get_nifty50_symbols()
        historical_data_map = self._fetch_all_historical_data(fyers_handler, symbols)

        if not historical_data_map:
            log.error("Halting training: No data available."); return

        env = TradingEnvironment(historical_data_map)
        log.info("Training PPO model with multi-factor data...")
        self.model = PPO("MlpPolicy", env, verbose=1, tensorboard_log="./ppo_tensorboard/")
        self.model.learn(total_timesteps=config.TRAINING_TIMESTEPS)
        log.info(f"Training complete. Saving model to {self.model_path}")
        self.model.save(self.model_path)

    def load_model(self):
        log.info(f"Attempting to load pre-trained model from {self.model_path}")
        if not os.path.exists(self.model_path):
            log.error(f"No pre-trained model found at {self.model_path}."); return False
        try:
            self.model = PPO.load(self.model_path)
            log.info("Pre-trained model loaded successfully."); return True
        except Exception as e:
            log.critical(f"Could not load model: {e}", exc_info=True); return False

    def predict(self, observation):
        if self.model is None: raise ValueError("Model not loaded.")
        action, _ = self.model.predict(observation, deterministic=True)
        return action