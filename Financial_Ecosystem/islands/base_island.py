import random
import copy
import pandas as pd

def get_master_genome_template():
    """
    Universal Master Genome containing all chromosomes across all trading styles.
    Every bot instance reads and evolves this full dictionary.
    """
    return {
        # --- Trend Chromosomes ---
        'fast_ma_period': random.randint(5, 20),
        'slow_ma_period': random.randint(30, 200),
        
        # --- Momentum & Oscillator Chromosomes ---
        'rsi_oversold': random.randint(20, 40),
        'rsi_overbought': random.randint(60, 85),
        'rsi_period': 14,
        
        # --- Breakout Chromosomes ---
        'breakout_window': random.randint(10, 50),
        
        # --- Volume Chromosomes ---
        'volume_multiplier': round(random.uniform(1.5, 5.0), 2),
        
        # --- Volatility Chromosomes ---
        'atr_multiplier': round(random.uniform(1.0, 3.0), 2),
        
        # --- Evolved Internal Exit Chromosomes ---
        'evolved_take_profit': round(random.uniform(0.02, 0.15), 4),
        'evolved_stop_loss': round(random.uniform(0.01, 0.08), 4),
        'evolved_max_holding_bars': random.randint(10, 120),
        
        # --- Sizing Chromosome ---
        'position_size_pct': round(random.uniform(0.05, 0.30), 2),

        # -- overseer chomosome (universalized) ---
        'conviction_threshold': 3,
    }

class BaseBot:
    def __init__(self, genome=None, initial_capital=100000.0):
        self.genome = genome if genome else get_master_genome_template()
        self.initial_capital = initial_capital
        self.fitness_score = initial_capital
        self.completed_trades = 0        
        self.active_position = None      
        self.trade_history = []          # Tracks detailed records of closed trades
    def reset_state(self):
        """Clears trading history and resets capital for a new evaluation window."""
        self.fitness_score = self.initial_capital
        self.completed_trades = 0        
        self.active_position = None      
        self.trade_history = []

    def generate_signal(self, market_slice) -> str:
        if market_slice.empty:
            return "HOLD"
            
        latest = market_slice.iloc[-1]

        # 1. EVALUATE EVOLVED EXIT CHROMOSOMES (Position Management)
        if self.active_position is not None:
            self.active_position['bars_held'] += 1
            entry_price = self.active_position['entry_price']
            bars_held = self.active_position['bars_held']
            
            exit_price = latest['close']
            pnl = exit_price - entry_price
            pnl_pct = pnl / entry_price
            
            # Bot uses its own evolved genetic thresholds to exit
            if (pnl_pct >= self.genome['evolved_take_profit'] or
                pnl_pct <= -self.genome['evolved_stop_loss'] or
                bars_held >= self.genome['evolved_max_holding_bars'] or
                latest.get('rsi_14', 50) >= self.genome['rsi_overbought']):
                
                # Log completed trade details for DataFrame reporting
                self.trade_history.append({
                    'entry_price': entry_price,
                    'exit_price': exit_price,
                    'pnl': pnl,
                    'pnl_pct': pnl_pct,
                    'bars_held': bars_held
                })
                
                self.active_position = None
                self.completed_trades += 1
                return "SELL"
                
            return "HOLD"

        # 2. EVALUATE ENTRY CHROMOSOMES (Dynamic Multi-Factor Scoring Engine)
        signal = self._evaluate_entry_chromosomes(market_slice)
        
        if signal == "BUY":
            self.active_position = {
                'entry_price': latest['close'],
                'bars_held': 0
            }
            
        return signal

    def get_trade_history_df(self) -> pd.DataFrame:
        """Returns the bot's trade history as a pandas DataFrame."""
        if not self.trade_history:
            return pd.DataFrame(columns=['entry_price', 'exit_price', 'pnl', 'pnl_pct', 'bars_held'])
        return pd.DataFrame(self.trade_history)

    def _evaluate_entry_chromosomes(self, market_slice) -> str:
        latest = market_slice.iloc[-1]
        score = 0

        fast_period = int(self.genome['fast_ma_period'])
        slow_period = int(self.genome['slow_ma_period'])
        
        if len(market_slice) < max(fast_period, slow_period, int(self.genome['breakout_window'])):
            return "HOLD"

        fast_ma = market_slice['close'].rolling(fast_period).mean().iloc[-1]
        slow_ma = market_slice['close'].rolling(slow_period).mean().iloc[-1]

        if fast_ma > slow_ma:
            score += 1
        else:
            score -= 1

        rsi = latest.get('rsi_14', 50)
        if rsi <= self.genome['rsi_oversold']:
            score += 2

        breakout_window = int(self.genome['breakout_window'])
        recent_high = market_slice['high'].iloc[-breakout_window:-1].max()
        if latest['close'] > recent_high:
            score += 2

        vol_mean = market_slice['volume'].iloc[-20:-1].mean()
        if vol_mean > 0 and latest['volume'] > (vol_mean * self.genome['volume_multiplier']):
            score += 1

        if score >= 3:
            return "BUY"

        return "HOLD"

    def calculate_metrics(self):
        if hasattr(self, 'final_capital'):
            self.fitness_score = self.final_capital
        elif self.fitness_score == 0.0:
            self.fitness_score = self.initial_capital

    def mutate(self):
        for key in self.genome:
            if random.random() < 0.15:
                val = self.genome[key]
                if isinstance(val, int):
                    self.genome[key] = max(1, val + random.choice([-2, -1, 1, 2]))
                elif isinstance(val, float):
                    delta = random.uniform(-0.02, 0.02)
                    self.genome[key] = round(max(0.001, val + delta), 4)


class BaseIsland:
    def __init__(self, name, population_size=50):
        self.name = name
        self.population_size = population_size
        self.population = self._initialize_population()
        
        # --- NEW: Permanent memory for the >5% ROI Champion ---
        self.vault_genome = None  

    def _initialize_population(self):
        bots = []
        for _ in range(self.population_size):
            bot = BaseBot()
            bot.lineage = self.name  # Stamp native bots with pure island name
            bots.append(bot)
        return bots

    def evolve_generation(self, train_df, backtester):
        for bot in self.population:
            bot.reset_state()
            
            # 1. Run the backtest on the training window to establish fitness
            final_capital = backtester.run_backtest(bot, train_df)
            bot.fitness_score = final_capital
            
            # 2. Metrics calculation
            if hasattr(bot, 'calculate_metrics'):
                bot.calculate_metrics()
            elif hasattr(bot, 'calculate_performance_stats'):
                stats = bot.calculate_performance_stats()
                if isinstance(stats, dict) and 'total_trades' in stats:
                    bot.completed_trades = stats['total_trades']
                    
        # 3. Sort population so get_champion() grabs the top performer
        self.population.sort(key=lambda x: getattr(x, 'fitness_score', 0), reverse=True)

        def reproduction_score(bot):
            capital_score = bot.fitness_score if bot.fitness_score > 0 else 100000.0
            trades = getattr(bot, 'completed_trades', 0)
            if trades < 4:
                return 90000.0 + (trades * 2000.0)  
            return capital_score

        self.population.sort(key=reproduction_score, reverse=True)
        
        elite_count = int(self.population_size * 0.20)
        elites = self.population[:elite_count]
        new_population = copy.deepcopy(elites)
        
        for elite in new_population:
            elite.reset_state()

        # --- THE ELITE RE-INJECTION (PREVENTS CATASTROPHIC FORGETTING) ---
        if self.vault_genome:
            # 1. Guarantee the pure champion stays in the breeding pool (overwrites worst elite)
            pure_vault_bot = self.population[0].__class__(genome=copy.deepcopy(self.vault_genome))
            pure_vault_bot.lineage = f"{self.name}-Vault-Prime"
            pure_vault_bot.reset_state()
            new_population[-1] = pure_vault_bot

            # 2. Seed a few mutated clones of the champion directly into the new population
            vault_clone_count = max(1, int(self.population_size * 0.05)) # 5% of pop
            for _ in range(vault_clone_count):
                mutated_bot = self.population[0].__class__(genome=copy.deepcopy(self.vault_genome))
                mutated_bot.lineage = f"{self.name}-Vault-Variant"
                mutated_bot.mutate()
                mutated_bot.reset_state()
                new_population.append(mutated_bot)

        while len(new_population) < self.population_size:
            parent1 = random.choice(elites)
            parent2 = random.choice(elites)
            child = self.crossover(parent1, parent2)
            child.mutate()
            new_population.append(child)
            
        self.population = new_population

    def crossover(self, parent1, parent2):
        child_genome = {}
        for key in parent1.genome:
            child_genome[key] = random.choice([parent1.genome[key], parent2.genome[key]])
        
        child_bot = parent1.__class__(genome=child_genome)
        return child_bot

    def get_champion(self):
        return self.population[0]

    def inject_champion_genome(self, alien_genome, injection_rate=0.20):
        """
        Injects a genome into the population, replacing the weakest bots.
        """
        # --- NEW: Lock the incoming champion into the Island's permanent vault ---
        self.vault_genome = copy.deepcopy(alien_genome)

        num_to_inject = max(1, int(self.population_size * injection_rate))

        def reproduction_score(bot):
            capital_score = bot.fitness_score if bot.fitness_score > 0 else 100000.0
            trades = getattr(bot, 'completed_trades', 0)
            if trades < 4:
                return 90000.0 + (trades * 2000.0)
            return capital_score

        self.population.sort(key=reproduction_score, reverse=True)
        
        for i in range(num_to_inject):
            migrant_bot = self.population[0].__class__(genome=copy.deepcopy(alien_genome))
            
            if hasattr(migrant_bot, 'lineage'):
                migrant_bot.lineage = f"{migrant_bot.lineage}-Migrant"
            else:
                migrant_bot.lineage = f"{self.name}-Migrant"
                
            self.population[-(i + 1)] = migrant_bot