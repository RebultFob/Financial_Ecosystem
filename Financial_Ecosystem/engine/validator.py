import pandas as pd
import numpy as np

class WalkForwardValidator:
    def __init__(self, backtester):
        self.backtester = backtester

    def generate_rolling_windows(self, df, train_months=1, test_months=1):
        windows = []
        df = df.copy()
        
        if 'date' in df.columns:
            df['date'] = pd.to_datetime(df['date'])
        else:
            df = df.reset_index()
            df['date'] = pd.to_datetime(df['date'])
            
        # Get unique sorted trading dates to avoid duplicate index crashes
        unique_dates = np.sort(df['date'].unique())
        
        if len(unique_dates) == 0:
            raise ValueError("WalkForwardValidator Error: No unique dates found in dataset.")
            
        start_date = pd.to_datetime(unique_dates[0])
        end_date = pd.to_datetime(unique_dates[-1])
        
        current_train_start = start_date
        
        while True:
            train_end = current_train_start + pd.DateOffset(months=train_months)
            test_end = train_end + pd.DateOffset(months=test_months)
            
            if test_end > end_date:
                break
                
            # Filter safely using explicit boolean masks on the date column
            train_df = df[(df['date'] >= current_train_start) & (df['date'] <= train_end)]
            test_df = df[(df['date'] > train_end) & (df['date'] <= test_end)]
            
            if not train_df.empty and not test_df.empty:
                windows.append({
                    'train': train_df.reset_index(drop=True),
                    'test': test_df.reset_index(drop=True),
                    'train_period': f"{current_train_start.strftime('%Y-%m-%d')} to {train_end.strftime('%Y-%m-%d')}",
                    'test_period': f"{train_end.strftime('%Y-%m-%d')} to {test_end.strftime('%Y-%m-%d')}"
                })
            
            current_train_start = current_train_start + pd.DateOffset(months=test_months)
            
        if not windows:
            raise ValueError(f"WalkForwardValidator generated 0 windows between {start_date.strftime('%Y-%m-%d')} and {end_date.strftime('%Y-%m-%d')}.")
            
        return windows

    def evaluate_island(self, island, train_df, test_df, generations=5):
        for gen in range(generations):
            island.evolve_generation(train_df, self.backtester)
            
        champion = island.get_champion()
        
        if champion:
            champion.reset_state()
            final_capital = self.backtester.run_backtest(champion, test_df)
            champion.fitness_score = final_capital
        else:
            final_capital = 100000.0
            
        return champion, final_capital