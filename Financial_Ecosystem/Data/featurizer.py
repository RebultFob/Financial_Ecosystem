#import modules
import pandas as pd
import numpy as np
#end import
class MarketFeaturizer:
    def __init__(self):
        pass

    def add_technical_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Computes technical indicators required across the Bull, Bear, Turtle, and Fox islands.
        Expects columns: ['ticker', 'date', 'open', 'high', 'low', 'close', 'adj_close', 'volume']
        """
        df = df.copy()
        transformed_dfs = []
        
        # Group by ticker to ensure calculations are entirely independent per asset
        for ticker, group in df.groupby('ticker'):
            group = group.sort_values('date').copy()
            
            # 1. Momentum & Trend (Bull / Bear Islands)
            group['sma_50'] = group['close'].rolling(window=50).mean()
            group['sma_200'] = group['close'].rolling(window=200).mean()
            
            # RSI (14-period)
            delta = group['close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
            rs = gain / (loss + 1e-8)
            group['rsi_14'] = 100 - (100 / (1 + rs))
            
            # 2. Volatility & Breakout Channels (Turtle Island)
            group['atr_14'] = self._calculate_atr(group, window=14)
            group['rolling_max_20'] = group['high'].rolling(window=20).max()
            group['rolling_min_20'] = group['low'].rolling(window=20).min()
            
            # 3. Volume Anomalies (Fox Island asymmetric momentum)
            group['volume_sma_20'] = group['volume'].rolling(window=20).mean()
            group['volume_ratio'] = group['volume'] / (group['volume_sma_20'] + 1e-8)
            
            transformed_dfs.append(group)
            
        return pd.concat(transformed_dfs).sort_values(by=['date', 'ticker']).reset_index(drop=True)

    def _calculate_atr(self, df: pd.DataFrame, window: int = 14) -> pd.Series:
        """Calculates Average True Range using vectorized pandas operations."""
        high_low = df['high'] - df['low']
        high_close = np.abs(df['high'] - df['close'].shift())
        low_close = np.abs(df['low'] - df['close'].shift())
        
        true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        return true_range.rolling(window=window).mean()

    def merge_point_in_time_fundamentals(self, price_df: pd.DataFrame, fundamentals_df: pd.DataFrame) -> pd.DataFrame:
        """
        Prepares and aligns point-in-time fundamental metrics for the Venture Scout island.
        """
        if fundamentals_df.empty:
            price_df['fundamental_score'] = 0.0
            return price_df
            
        # Pivot fundamental metrics so each metric becomes its own column
        pivot_fund = fundamentals_df.pivot_table(
            index=['ticker', 'available_date'], 
            columns='metric_name', 
            values='value'
        ).reset_index()
        
        # Merge back to price data matching ticker and keeping publication lag in mind
        # (Merged via outer/asof join logic in production pipelines)
        merged_df = pd.merge_asof(
            price_df.sort_values('date'),
            pivot_fund.sort_values('available_date'),
            left_on='date',
            right_on='available_date',
            by='ticker',
            direction='backward'
        )
        
        return merged_df