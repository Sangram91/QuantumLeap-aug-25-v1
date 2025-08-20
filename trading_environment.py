# QuantumLeap/trading_environment.py
import logging
import gymnasium as gym
import numpy as np
import random
import config

log = logging.getLogger(__name__)

class TradingEnvironment(gym.Env):
    def __init__(self, data_map):
        super(TradingEnvironment, self).__init__()
        log.info("Initializing Multi-Stock TradingEnvironment.")
        
        self.stock_data = {
            symbol: df for symbol, df in data_map.items() 
            if len(df) > config.LOOK_BACK_WINDOW
        }

        self.symbols = list(self.stock_data.keys())
        if not self.symbols:
            raise ValueError("No valid stock data provided to the environment.")

        self.look_back_window = config.LOOK_BACK_WINDOW
        self.feature_columns = ['close', 'MACD_12_26_9', 'RSI_14', 'bbl_20_2.0', 'bbu_20_2.0', 'pe_ratio', 'sentiment']
        
        self.action_space = gym.spaces.Discrete(len(self.symbols) * 2 + 1)
        
        stock_obs_space = self.look_back_window * len(self.feature_columns)
        self.observation_space = gym.spaces.Box(
            low=-np.inf, high=np.inf,
            shape=(stock_obs_space + len(self.symbols) + 1,),
            dtype=np.float32
        )
        self.reset()
        log.info("Multi-Stock TradingEnvironment instance created.")

    def _get_observation(self):
        self.current_symbol = random.choice(self.symbols)
        df = self.stock_data[self.current_symbol]
        
        if self.current_step >= len(df):
            self.current_step = len(df) - 1

        frame = df.iloc[self.current_step - self.look_back_window + 1 : self.current_step + 1]
        obs = frame[self.feature_columns].values.flatten()
        
        portfolio_state = np.append(list(self.shares_held.values()), self.balance)
        return np.append(obs, portfolio_state).astype(np.float32)

    def reset(self, seed=None):
        super().reset(seed=seed)
        self.balance = config.INITIAL_BALANCE
        self.shares_held = {symbol: 0 for symbol in self.symbols}
        self.net_worth = config.INITIAL_BALANCE
        min_len = min(len(df) for df in self.stock_data.values())
        self.current_step = np.random.randint(self.look_back_window, min_len - 1)
        return self._get_observation(), {}

    def step(self, action):
        prev_net_worth = self.net_worth
        
        if action > 0:
            stock_index = (action - 1) // 2
            buy_or_sell = (action - 1) % 2
            symbol_to_act = self.symbols[stock_index]
            current_price = self.stock_data[symbol_to_act].loc[self.current_step, 'close']

            if buy_or_sell == 0: # Buy
                cost = current_price * (1 + config.TRANSACTION_COST_PCT)
                if self.balance > cost:
                    self.shares_held[symbol_to_act] += 1
                    self.balance -= cost
            else: # Sell
                if self.shares_held[symbol_to_act] > 0:
                    self.shares_held[symbol_to_act] -= 1
                    self.balance += current_price * (1 - config.TRANSACTION_COST_PCT)

        current_holdings_value = 0
        for symbol, shares in self.shares_held.items():
            current_price = self.stock_data[symbol].loc[self.current_step, 'close']
            current_holdings_value += shares * current_price
            
        self.net_worth = self.balance + current_holdings_value
        reward = self.net_worth - prev_net_worth
        if action == 0:
            reward += config.HOLD_PENALTY * len(self.symbols)

        self.current_step += 1
        min_len = min(len(df) for df in self.stock_data.values())
        terminated = self.current_step >= min_len - 1 or self.net_worth <= config.INITIAL_BALANCE * 0.5
        
        return self._get_observation(), reward, terminated, False, {}