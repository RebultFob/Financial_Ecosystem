import random
import copy
from abc import ABC, abstractmethod
import pandas as pd
import numpy as np

def get_master_genome_template():
    """Returns the universal master genome with neutral baseline values."""
    return {
        # 1. Risk & Capital Management (Universal)
        'stop_loss_pct': 0.05,
        'take_profit_pct': 0.10,
        'position_size_pct': 0.10,
        
        # 2. Bull/Bear Island (Trend & Momentum)
        'fast_ma_period': 10,
        'slow_ma_period': 50,
        'rsi_period': 14,
        'rsi_overbought': 70,
        'rsi_oversold': 30,
        'rsi_panic_cover': 20,
        
        # 3. Turtle Island (Donchian Trend Following)
        'breakout_window': 20,       
        'exit_window': 10,           
        'atr_multiplier': 2.0,       
        
        # 4. Scout Island (Fundamental & Value)
        'max_debt_to_equity': 1.5,   
        
        # 5. Fox Island (Event-Driven & Volatility Breakout)
        'volume_spike_multiplier': 3.0,  
        'volume_multiplier': 3.0,
        'price_expansion_min': 0.02,     
        'hold_duration': 5,              
        
        # 6. Survival/Behavioral Genes
        'flat_cash_threshold': 0.0   
    }


class BaseBot(ABC):
    def __init__(self, genome=None, initial_capital=100000.0): 
        if genome is None:
            self.genome = get_master_genome_template()
        else:
            self.genome = genome

        self.fitness_score = 0.0          
        self.lineage = "Native"  

        # Ledger to track every buy/sell execution
        self.trade_log = []
        self.initial_capital = initial_capital
# STATE TRACKING: Prevents missing attribute crashes during trade holding
        self.days_held = 0
    def record_trade(self, date, action, ticker, price, shares, total_capital):
        """Appends a buy or sell execution to the bot's permanent record with ROI tracking."""
        roi_pct = ((total_capital - self.initial_capital) / self.initial_capital) * 100
        
        self.trade_log.append({
            'date': date,
            'action': action.upper(),  
            'ticker': ticker,
            'price': round(price, 2),
            'shares': round(shares, 4),
            'total_capital': round(total_capital, 2),
            'roi_pct': round(roi_pct, 2)
        })

    def get_trade_history_df(self):
        """Converts internal trade log into a structured Pandas DataFrame."""
        if not self.trade_log:
            return pd.DataFrame(columns=['date', 'action', 'ticker', 'price', 'shares', 'total_capital', 'roi_pct'])
        return pd.DataFrame(self.trade_log)

    def calculate_performance_stats(self) -> dict:
        """Computes all detailed performance statistics from the trade ledger."""
        df = self.get_trade_history_df()
        final_val = self.fitness_score if self.fitness_score > 0 else self.initial_capital
        total_roi = ((final_val - self.initial_capital) / self.initial_capital) * 100

        if df.empty or len(df) < 2:
            return {
                'total_roi': total_roi,
                'final_value': final_val,
                'total_trades': 0,
                'win_rate': 0.0,
                'profit_factor': 0.0,
                'max_drawdown': 0.0
            }

        # Pair up buys and sells to evaluate trade outcomes
        completed_trades = []
        buy_record = None
        for _, row in df.iterrows():
            if 'BUY' in row['action']:
                buy_record = row
            elif 'SELL' in row['action'] and buy_record is not None:
                pnl = (row['price'] - buy_record['price']) * row['shares']
                completed_trades.append(pnl)
                buy_record = None

        total_trades = len(completed_trades)
        wins = [t for t in completed_trades if t > 0]
        losses = [t for t in completed_trades if t <= 0]

        win_rate = (len(wins) / total_trades * 100) if total_trades > 0 else 0.0
        
        gross_profits = sum(wins) if wins else 0.0
        gross_losses = abs(sum(losses)) if losses else 0.0
        profit_factor = (gross_profits / gross_losses) if gross_losses > 0 else (99.9 if gross_profits > 0 else 0.0)

        # Calculate Max Drawdown from total capital trajectory
        capital_series = df['total_capital']
        peak = capital_series.cummax()
        drawdown = (capital_series - peak) / peak
        max_drawdown = drawdown.min() * 100 if not drawdown.empty else 0.0

        return {
            'total_roi': total_roi,
            'final_value': final_val,
            'total_trades': total_trades,
            'win_rate': win_rate,
            'profit_factor': profit_factor,
            'max_drawdown': max_drawdown
        }

    def display_rules(self) -> str:
        """Formats the bot's full statistical report, explanations, and genome configuration."""
        stats = self.calculate_performance_stats()

        report = f"==================================================\n"
        report += f"=== CHAMPION REPORT | Lineage: {self.lineage} ===\n"
        report += f"==================================================\n"
        report += f"PERFORMANCE STATISTICS & EXPLANATIONS:\n"
        report += f"  - Final Portfolio Value   : ${stats['final_value']:,.2f}\n"
        report += f"    └─ Description          : Total ending capital including cash and open positions.\n"
        
        report += f"  - Out-of-Sample ROI       : {stats['total_roi']:+.2f}%\n"
        report += f"    └─ Description          : Return on Investment percentage relative to $100k start.\n"
        
        report += f"  - Total Completed Trades  : {stats['total_trades']}\n"
        report += f"    └─ Description          : Number of full buy-and-sell execution cycles completed.\n"
        
        report += f"  - Win Rate                : {stats['win_rate']:.1f}%\n"
        report += f"    └─ Description          : Percentage of completed trades that returned a net profit.\n"
        
        report += f"  - Profit Factor           : {stats['profit_factor']:.2f}\n"
        report += f"    └─ Description          : Ratio of gross profits to gross losses (>1.0 is profitable).\n"
        
        report += f"  - Max Drawdown            : {stats['max_drawdown']:.2f}%\n"
        report += f"    └─ Description          : Maximum peak-to-trough capital decline experienced during test.\n"
        
        report += f"--------------------------------------------------\n"
        report += f"ACTIVE GENOME PARAMETERS:\n"
        for key, value in self.genome.items():
            if isinstance(value, float):
                report += f"  - {key.ljust(25)}: {value:.4f}\n"
            else:
                report += f"  - {key.ljust(25)}: {value}\n"
        report += f"==================================================\n"
                
        return report

    def generate_signal(self, market_slice) -> str:
        """Evaluates the complete genome sequence against the current market slice."""
        max_lookback = max(
            int(self.genome.get('slow_ma_period', 50)), 
            int(self.genome.get('breakout_window', 20))
        )
        if len(market_slice) < max_lookback:
            return "HOLD"

        latest = market_slice.iloc[-1]
        
        # Layer 1: Hard Gates
        if latest.get('debt_to_equity', 0.0) > self.genome.get('max_debt_to_equity', 1.5):
            return "HOLD"
        if latest.get('atr', 1.0) < self.genome.get('flat_cash_threshold', 0.0):
            return "HOLD"

        # Layer 2: Exit & Panic Cover
        rsi = latest.get('rsi', 50)
        if rsi >= self.genome.get('rsi_overbought', 70):
            return "SELL"
            
        exit_window = max(2, int(self.genome.get('exit_window', 10)))
        if latest['close'] < market_slice['low'].iloc[-exit_window:-1].min():
            return "SELL"

        # Layer 3: Entry Triggers
        vol_lookback = market_slice['volume'].iloc[-20:-1].mean()
        vol_spike = latest['volume'] > (vol_lookback * self.genome.get('volume_spike_multiplier', 3.0))
        price_expansion = (latest['close'] - latest['open']) / latest['open']
        fox_entry = vol_spike and (price_expansion >= self.genome.get('price_expansion_min', 0.02))

        breakout_window = max(2, int(self.genome.get('breakout_window', 20)))
        turtle_entry = latest['close'] > market_slice['high'].iloc[-breakout_window:-1].max()

        fast_ma = latest.get(f"ma_{int(self.genome.get('fast_ma_period', 10))}", latest['close'])
        slow_ma = latest.get(f"ma_{int(self.genome.get('slow_ma_period', 50))}", latest['close'])
        bull_entry = (fast_ma > slow_ma) and (rsi <= self.genome.get('rsi_oversold', 30))

        if fox_entry or turtle_entry or bull_entry:
            return "BUY"

        return "HOLD"

    def mutate(self, mutation_rate=0.25, mutation_strength=0.2):
        for key in self.genome:
            if random.random() < mutation_rate:
                shift = random.uniform(-mutation_strength, mutation_strength)
                new_value = self.genome[key] + (self.genome[key] * shift)
                if any(w in key for w in ['period', 'window', 'duration']):
                    self.genome[key] = max(2, int(round(new_value)))
                else:
                    self.genome[key] = round(new_value, 4)
                if 'pct' in key or 'threshold' in key or 'expansion' in key:
                    self.genome[key] = max(0.001, self.genome[key])

    def crossover(self, partner):
        child = copy.deepcopy(self)
        child.fitness_score = 0.0  
        child.trade_log = []  
        for key in self.genome:
            if random.random() > 0.5 and key in partner.genome:
                child.genome[key] = partner.genome[key]
                    
        if self.lineage != partner.lineage:
            p1 = self.lineage.split('->')[-1].replace('Hybrid(', '').replace(')', '').split('_x_')[0]
            p2 = partner.lineage.split('->')[-1].replace('Hybrid(', '').replace(')', '').split('_x_')[0]
            child.lineage = f"Hybrid({p1[:6]}_x_{p2[:6]})"
        else:
            child.lineage = self.lineage
        return child


class BaseIsland(ABC):
    # ... existing methods ...
    def inject_champion_genome(self, saved_genome: dict, injection_rate: float = 0.20):
        """
        Replaces a percentage of the island's starting population with a known winning genome.
        This provides a massive head start without eliminating genetic diversity completely.
        """
        # Guard clause: do nothing if no genome was loaded or population is empty
        if not saved_genome or not self.population:
            return

        num_to_inject = int(self.population_size * injection_rate)
        
        for i in range(num_to_inject):
            # Deep copy to ensure they don't share the exact same dictionary reference in memory
            self.population[i].genome = copy.deepcopy(saved_genome)
            self.population[i].lineage = "Vault-Injected"
    def __init__(self, name, population_size=50):
        self.name = name
        self.population_size = population_size
        self.population = self._initialize_population()

        
    @abstractmethod
    def _initialize_population(self):
        pass

    def get_champion(self) -> BaseBot:
        """Returns the best bot, ensuring it meets profitability criteria if possible."""
        if not self.population:
            return None
        
        # Sort descending by fitness score
        sorted_pop = sorted(self.population, key=lambda b: b.fitness_score, reverse=True)
        top_bot = sorted_pop[0]
        
        return top_bot

    def evolve_generation(self):
        self.population.sort(key=lambda x: x.fitness_score, reverse=True)
        elite_count = int(self.population_size * 0.20)
        elites = self.population[:elite_count]
        new_population = copy.deepcopy(elites)
        
        while len(new_population) < self.population_size:
            child = random.choice(elites).crossover(random.choice(elites))
            child.mutate()
            new_population.append(child)
            
        self.population = new_population