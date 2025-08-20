# QuantumLeap/data_handler.py
import logging
import random
import pandas as pd
import pandas_ta as ta

def get_nifty50_symbols():
    logging.info("Fetching Nifty 50 constituents from reliable local list...")
    nifty_50_stocks = [
        "ADANIENT", "ADANIPORTS", "APOLLOHOSP", "ASIANPAINT", "AXISBANK",
        "BAJAJ-AUTO", "BAJFINANCE", "BAJAJFINSV", "BPCL", "BHARTIARTL",
        "BRITANNIA", "CIPLA", "COALINDIA", "DIVISLAB", "DRREDDY",
        "EICHERMOT", "GRASIM", "HCLTECH", "HDFCBANK", "HDFCLIFE",
        "HEROMOTOCO", "HINDALCO", "HINDUNILVR", "ICICIBANK", "ITC",
        "INDUSINDBK", "INFY", "JSWSTEEL", "KOTAKBANK", "LTIM",
        "LT", "M&M", "MARUTI", "NESTLEIND", "NTPC",
        "ONGC", "POWERGRID", "RELIANCE", "SBILIFE", "SBIN",
        "SUNPHARMA", "TCS", "TATACONSUM", "TATAMOTORS", "TATASTEEL",
        "TECHM", "TITAN", "ULTRACEMCO", "UPL", "WIPRO"
    ]
    fyers_symbols = [f"NSE:{symbol}-EQ" for symbol in nifty_50_stocks]
    logging.info(f"Successfully loaded {len(fyers_symbols)} Nifty 50 symbols.")
    return fyers_symbols

def get_financial_data(symbol):
    return { "pe_ratio": 25 + (random.random() - 0.5) * 10, "debt_to_equity": 0.5 + (random.random() - 0.5) * 0.4 }

def get_news_sentiment(symbol):
    return (random.random() - 0.5) * 2

def process_dataframe_for_analysis(df):
    try:
        df.ta.macd(append=True)
        df.ta.rsi(append=True)
        df.ta.bbands(append=True, col_names=('bbl_20_2.0', 'bbm_20_2.0', 'bbu_20_2.0', 'bbb_20_2.0', 'bbp_20_2.0'))
        df.dropna(inplace=True)
        df.reset_index(drop=True, inplace=True)
        return df
    except Exception as e:
        logging.error(f"Could not calculate features for dataframe: {e}")
        return None