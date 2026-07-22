import pandas as pd
import numpy as np
from datetime import datetime
import yfinance as yf

def load_real_prices(tickers=['AAPL', 'MSFT', 'GOOGL', 'NVDA'], start_date="2018-01-01", end_date="2026-01-01"):
    """
    Pulls real-world daily price history using yfinance and formats it for the DataLoader.
    """
    print(f"[Data] Downloading real market data for: {tickers}...")
    
    # Download data as a multi-index dataframe
    raw_data = yf.download(tickers, start=start_date, end=end_date, group_by='ticker', auto_adjust=True)
    
    formatted_dfs = []
    
    for ticker in tickers:
        if len(tickers) == 1:
            df = raw_data.copy()
        else:
            if ticker not in raw_data.columns.levels[0]:
                continue
            df = raw_data[ticker].copy()
            
        df = df.reset_index()
        # Standardize column names
        df.columns = [str(col).lower() for col in df.columns]
        
        # Ensure standard schema: ['ticker', 'date', 'open', 'high', 'low', 'close', 'adj_close', 'volume']
        df['ticker'] = ticker
        
        # yfinance with auto_adjust=True makes 'close' the adjusted close
        if 'adj close' in df.columns:
            df['adj_close'] = df['adj code'] if 'adj code' in df.columns else df['close']
        else:
            df['adj_close'] = df['close']
            
        # Clean up column mapping
        rename_map = {'date': 'date', 'open': 'open', 'high': 'high', 'low': 'low', 'close': 'close', 'volume': 'volume'}
        df = df.rename(columns=rename_map)
        
        # Keep only required columns
        required_cols = ['ticker', 'date', 'open', 'high', 'low', 'close', 'adj_close', 'volume']
        # If any column is missing, create a safe fallback
        for col in required_cols:
            if col not in df.columns and col != 'adj_close':
                raise ValueError(f"Missing expected price column: {col}")
            if col == 'adj_close' and col not in df.columns:
                df['adj_close'] = df['close']
                
        formatted_dfs.append(df[required_cols])
        
    master_price_df = pd.concat(formatted_dfs, ignore_index=True)
    master_price_df.dropna(inplace=True)
    return master_price_df

class DataLoader:
    def __init__(self, price_data_df: pd.DataFrame, fundamental_data_df: pd.DataFrame = None):
        """
        DataLoader initializes the core datasets and ensures proper datetime sorting.
        
        price_data_df expected columns:
            ['ticker', 'date', 'open', 'high', 'low', 'close', 'adj_close', 'volume']
            
        fundamental_data_df expected columns:
            ['ticker', 'period_end_date', 'available_date', 'metric_name', 'value']
        """
        self.price_df = price_data_df.copy()
        self.fundamental_df = fundamental_data_df.copy() if fundamental_data_df is not None else pd.DataFrame()
        
        self._prepare_data()

    def _prepare_data(self):
        """Ensures proper data types and chronological sorting."""
        if not self.price_df.empty:
            self.price_df['date'] = pd.to_datetime(self.price_df['date'])
            self.price_df.sort_values(by=['date', 'ticker'], inplace=True)
            self.price_df.reset_index(drop=True, inplace=True)

        if not self.fundamental_df.empty:
            self.fundamental_df['period_end_date'] = pd.to_datetime(self.fundamental_df['period_end_date'])
            self.fundamental_df['available_date'] = pd.to_datetime(self.fundamental_df['available_date'])
            self.fundamental_df.sort_values(by=['available_date', 'ticker'], inplace=True)
            self.fundamental_df.reset_index(drop=True, inplace=True)

    def get_price_slice(self, current_date: datetime) -> pd.DataFrame:
        """
        Returns all price history up to and including current_date.
        Strictly prevents looking ahead into future price bars.
        """
        current_date = pd.to_datetime(current_date)
        return self.price_df[self.price_df['date'] <= current_date]

    def get_point_in_time_fundamentals(self, current_date: datetime, ticker: str = None) -> pd.DataFrame:
        """
        Retrieves the LATEST fundamental reports publicly available on or before current_date.
        Enforces Point-in-Time safety using 'available_date'.
        """
        if self.fundamental_df.empty:
            return pd.DataFrame()
            
        current_date = pd.to_datetime(current_date)
        
        # Filter for data officially published on or before current_date
        valid_data = self.fundamental_df[self.fundamental_df['available_date'] <= current_date]
        
        if ticker:
            valid_data = valid_data[valid_data['ticker'] == ticker]
            
        if valid_data.empty:
            return pd.DataFrame()

        # For each metric per ticker, return only the most recent publication
        latest_fundamentals = (
            valid_data.sort_values('available_date')
            .groupby(['ticker', 'metric_name'])
            .last()
            .reset_index()
        )
        
        return latest_fundamentals