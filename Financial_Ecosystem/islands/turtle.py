import random
from .base_island import BaseBot, BaseIsland, get_master_genome_template

class TurtleBot(BaseBot):
    def __init__(self, genome=None):
        if genome is None:
            # Seed Gen 0 with Turtle strategy biases
            genome = get_master_genome_template()
            genome.update({
                'breakout_window': 20,            # 20-day high entry
                'exit_window': 10,                # 10-day low exit
                'atr_multiplier': 2.5,            # Trailing ATR volatility buffer
                'position_size_pct': 0.10
            })
        
        super().__init__(genome=genome)
        if genome is None:
            self.lineage = "Turtle_Native"

    def generate_signal(self, market_slice) -> str:
        """
        Executes Turtle logic: Buy multi-week high breakouts, hold until trend breaks.
        Expects featurized columns: 'high', 'low', 'close', 'atr_14'
        """
        if len(market_slice) < 60: # Need enough history for the windows
            return "HOLD"
            
        latest = market_slice.iloc[-1]
        
        # Extract dynamic windows from genome (cast to int for indexing)
        b_window = int(self.genome['breakout_window'])
        e_window = int(self.genome['exit_window'])
        
        # Calculate dynamic Donchian channels on the fly based on mutated genes
        rolling_max = market_slice['high'].shift(1).rolling(window=b_window).max().iloc[-1]
        rolling_min = market_slice['low'].shift(1).rolling(window=e_window).min().iloc[-1]
        
        # BUY LOGIC: Price breaks above the dynamic N-day high with sufficient volatility
        if latest['close'] > rolling_max and latest['atr_14'] > (latest['close'] * 0.02):
            return "BUY"
            
        # SELL LOGIC: Price closes below the shorter N-day low
        if latest['close'] < rolling_min:
            return "SELL"
            
        return "HOLD"

class TurtleIsland(BaseIsland):
    def __init__(self, population_size=50):
        super().__init__(name="Turtle", population_size=population_size)
        
    def _initialize_population(self):
        return [TurtleBot() for _ in range(self.population_size)]