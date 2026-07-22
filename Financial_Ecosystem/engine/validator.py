import pandas as pd
from .backtester import EventDrivenBacktester
import numpy as np

class WalkForwardValidator:
    def __init__(self, backtest_engine):
        """
        Manages rolling walk-forward windows and island evaluations.
        """
        self.backtest_engine = backtest_engine

    def generate_rolling_windows(self, df: pd.DataFrame, train_years: int = 2, test_years: int = 1):
        """
        Splits historical data into rolling train/test time windows.
        """
        df['date'] = pd.to_datetime(df['date'])
        min_date = df['date'].min()
        max_date = df['date'].max()
        
        windows = []
        current_train_start = min_date
        
        while True:
            train_end = current_train_start + pd.DateOffset(years=train_years)
            test_end = train_end + pd.DateOffset(years=test_years)
            
            if test_end > max_date:
                break
                
            train_mask = (df['date'] >= current_train_start) & (df['date'] < train_end)
            test_mask = (df['date'] >= train_end) & (df['date'] < test_end)
            
            train_df = df[train_mask]
            test_df = df[test_mask]
            
            if not train_df.empty and not test_df.empty:
                windows.append({
                    'train': train_df,
                    'test': test_df,
                    'train_period': f"{current_train_start.strftime('%Y-%m-%d')} to {train_end.strftime('%Y-%m-%d')}",
                    'test_period': f"{train_end.strftime('%Y-%m-%d')} to {test_end.strftime('%Y-%m-%d')}"
                })
                
            # Roll forward by test window length
            current_train_start += pd.DateOffset(years=test_years)
            
        return windows

    def run_backtest(self, bot, data_df, initial_capital=100000.0):
        """
        Executes a simulation run for a single bot over a dataframe 
        using the correct generate_signal method.
        """
        cash = initial_capital
        position = 0.0
        
        for i in range(1, len(data_df)):
            # Provide a rolling slice of data up to the current day 
            # so market_slice isn't empty and has context
            market_slice = data_df.iloc[:i+1]
            
            # Call the correct method name from your bot class
            signal = bot.generate_signal(market_slice)
            
            row = data_df.iloc[i]
            price = row['close']
            
            # Process signals based on your bot's string outputs
            if signal == "BUY" and position == 0:
                position = cash / price
                cash = 0.0
            elif signal == "SELL" and position > 0: # Or short entry depending on asset type
                cash = position * price
                position = 0.0
                
        final_value = cash + (position * data_df.iloc[-1]['close'] if position > 0 else 0.0)
        return final_value

    def evaluate_island(self, island, train_df, test_df, generations=5):
        """
        Evolves bots on the training set, resets capital to $100,000, 
        and evaluates the champion on the out-of-sample test set.
        """
        STARTING_CAPITAL = 100000.0
        
        # 1. Enforce clean capital reset for all bots at the start of the window
        island.capital = STARTING_CAPITAL
        for bot in island.population:
            bot.cash = STARTING_CAPITAL
            bot.portfolio_value = STARTING_CAPITAL
            bot.positions = {}

        # 2. Evolutionary Training Loop
        for gen in range(generations):
            for bot in island.population:
                train_fitness = self.run_backtest(bot, train_df, initial_capital=STARTING_CAPITAL)
                bot.fitness_score = train_fitness
                
            island.evolve_generation()

        # 3. Select final champion from the training loop
        champion = max(island.population, key=lambda b: b.fitness_score)
        
        # 4. Out-of-Sample Test Evaluation with fresh $100k capital
        champion.cash = STARTING_CAPITAL
        champion.portfolio_value = STARTING_CAPITAL
        champion.positions = {}
        
        final_test_capital = self.run_backtest(champion, test_df, initial_capital=STARTING_CAPITAL)
        
        return champion, final_test_capital