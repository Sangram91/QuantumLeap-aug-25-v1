# QuantumLeap/paper_trader.py
import json
import os
import logging
from datetime import datetime

class PaperTrader:
    def __init__(self, initial_balance=1000000, portfolio_file='paper_portfolio.json'):
        self.portfolio_file = portfolio_file
        self.log = logging.getLogger(__name__)
        self._load_portfolio()
        if not hasattr(self, 'balance'):
            self.balance = initial_balance
        if not hasattr(self, 'positions'):
            self.positions = {}
        if not hasattr(self, 'trades'):
            self.trades = []

    def _load_portfolio(self):
        if os.path.exists(self.portfolio_file):
            try:
                with open(self.portfolio_file, 'r') as f:
                    data = json.load(f)
                    self.balance = data.get('balance', 1000000)
                    self.positions = data.get('positions', {})
                    self.trades = data.get('trades', [])
                self.log.info("Loaded existing paper portfolio.")
            except (json.JSONDecodeError, IOError) as e:
                self.log.error(f"Could not load portfolio, starting fresh: {e}")
                self._initialize_empty()
        else:
            self._initialize_empty()

    def _initialize_empty(self):
        self.balance = 1000000
        self.positions = {}
        self.trades = []
        self.log.info("Initialized new paper portfolio.")

    def _save_portfolio(self):
        portfolio_data = {
            'balance': self.balance,
            'positions': self.positions,
            'trades': self.trades
        }
        with open(self.portfolio_file, 'w') as f:
            json.dump(portfolio_data, f, indent=4)

    def execute_buy(self, symbol, quantity, price):
        cost = quantity * price
        if self.balance >= cost:
            self.balance -= cost
            if symbol in self.positions:
                current_qty = self.positions[symbol]['quantity']
                current_avg = self.positions[symbol]['avg_price']
                new_total_cost = (current_qty * current_avg) + cost
                new_total_qty = current_qty + quantity
                self.positions[symbol]['quantity'] = new_total_qty
                self.positions[symbol]['avg_price'] = new_total_cost / new_total_qty
            else:
                self.positions[symbol] = {'quantity': quantity, 'avg_price': price}
            self._log_trade(symbol, "BUY", quantity, price)
            self.log.info(f"PAPER BUY: {quantity} of {symbol} @ {price:.2f}")
            return True
        else:
            self.log.warning(f"PAPER BUY FAILED: Insufficient balance for {symbol}")
            return False

    def execute_sell(self, symbol, quantity, price):
        if symbol in self.positions and self.positions[symbol]['quantity'] >= quantity:
            revenue = quantity * price
            self.balance += revenue
            avg_buy_price = self.positions[symbol]['avg_price']
            profit_loss = (price - avg_buy_price) * quantity
            self.positions[symbol]['quantity'] -= quantity
            if self.positions[symbol]['quantity'] == 0:
                del self.positions[symbol]
            self._log_trade(symbol, "SELL", quantity, price, profit_loss)
            self.log.info(f"PAPER SELL: {quantity} of {symbol} @ {price:.2f}, P/L: {profit_loss:.2f}")
            return True
        else:
            self.log.warning(f"PAPER SELL FAILED: Not enough shares for {symbol}")
            return False

    def _log_trade(self, symbol, side, quantity, price, pnl=None):
        trade_record = {
            "timestamp": datetime.now().isoformat(), "symbol": symbol,
            "side": side, "quantity": quantity, "price": price, "pnl": pnl
        }
        self.trades.append(trade_record)
        self._save_portfolio()

    def get_portfolio_status(self, current_prices):
        holdings_value = 0; total_pnl = 0
        positions_with_pnl = []
        for symbol, data in self.positions.items():
            current_price = current_prices.get(symbol, data['avg_price'])
            invested_value = data['quantity'] * data['avg_price']
            current_value = data['quantity'] * current_price
            pnl = current_value - invested_value
            holdings_value += current_value; total_pnl += pnl
            positions_with_pnl.append({
                "symbol": symbol, "quantity": data['quantity'], "avg_price": data['avg_price'],
                "current_price": current_price, "pnl": pnl
            })
        net_worth = self.balance + holdings_value
        return {
            "balance": self.balance, "holdings_value": holdings_value,
            "net_worth": net_worth, "total_pnl": total_pnl,
            "positions": positions_with_pnl, "trades": self.trades[-20:]
        }