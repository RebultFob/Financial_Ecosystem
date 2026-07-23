import random
from islands.base_island import BaseBot, BaseIsland, get_master_genome_template

class ApexBot(BaseBot):
    def __init__(self, genome=None, initial_capital=100000.0):
        if genome is None:
            genome = get_master_genome_template()
            # NEW CHROMOSOME: How many factors must align to trigger a buy? (1 to 4)
            genome['conviction_threshold'] = random.randint(2, 4)
            
        super().__init__(genome=genome, initial_capital=initial_capital)
        self.lineage = "Apex-Native"

    def _evaluate_entry_chromosomes(self, market_slice) -> str:
        latest = market_slice.iloc[-1]
        score = 0
        
        # --- 1. TREND FACTOR (Bull / Scout Logic) ---
        fast_ma = market_slice['close'].rolling(int(self.genome['fast_ma_period'])).mean().iloc[-1]
        slow_ma = market_slice['close'].rolling(int(self.genome['slow_ma_period'])).mean().iloc[-1]
        if fast_ma > slow_ma:
            score += 1
            
        # --- 2. MOMENTUM / FEAR FACTOR (Bear Logic) ---
        rsi = latest.get('rsi_14', 50)
        if rsi <= self.genome['rsi_oversold']:
            score += 1
            
        # --- 3. VOLATILITY / BREAKOUT FACTOR (Turtle Logic) ---
        breakout_window = int(self.genome['breakout_window'])
        if len(market_slice) > breakout_window:
            recent_high = market_slice['high'].iloc[-breakout_window:-1].max()
            atr = latest.get('atr_14', 1.0)
            required_volatility = market_slice['close'].iloc[-1] * 0.01 * self.genome['atr_multiplier']
            
            if latest['close'] > recent_high and atr > required_volatility:
                score += 1
                
        # --- 4. VOLUME ANOMALY FACTOR (Fox Logic) ---
        vol_mean = market_slice['volume'].iloc[-20:-1].mean()
        if vol_mean > 0 and latest['volume'] > (vol_mean * self.genome['volume_multiplier']):
            score += 1
            
        # --- THE WATCHER'S DECISION ---
        # The bot must meet its own evolved conviction threshold to execute
        if score >= self.genome.get('conviction_threshold', 3):
            return "BUY"
            
        return "HOLD"

class ApexIsland(BaseIsland):
    def __init__(self, population_size=50):
        super().__init__(name="Apex", population_size=population_size)
        
    def _initialize_population(self):
        return [ApexBot() for _ in range(self.population_size)]