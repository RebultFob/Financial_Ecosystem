import random
from .base_island import BaseBot, BaseIsland, get_master_genome_template

class BullBot(BaseBot):
    def __init__(self, genome=None):
        if genome is None:
            # Seed Gen 0 with Bull strategy biases
            genome = get_master_genome_template()
            genome.update({
                'fast_ma_period': 10,
                'slow_ma_period': 50,
                'rsi_oversold': 35,
                'rsi_overbought': 75,
                'position_size_pct': 0.15
            })
        
        super().__init__(genome=genome)
        if genome is None:
            self.lineage = "Bull_Native"

    def generate_signal(self, market_slice) -> str:
        """
        Executes Bull logic: Buy aggressive momentum dips in macro uptrends.
        Expects featurized columns: 'sma_50', 'sma_200', 'rsi_14', 'volume_ratio'
        """
        if market_slice.empty:
            return "HOLD"
            
        # We only look at the very last row of the slice to prevent look-ahead bias
        latest = market_slice.iloc[-1]
        
        # Trend condition: Must be in a macro uptrend
        macro_uptrend = latest['sma_50'] > latest['sma_200']
        
        # BUY LOGIC: In an uptrend, RSI hits the evolving oversold gene, supported by volume
        if (macro_uptrend 
            and latest['rsi_14'] < self.genome['rsi_oversold'] 
            and latest['volume_ratio'] > self.genome['volume_multiplier']):
            return "BUY"
            
        # SELL LOGIC: The macro trend broke, OR the asset became severely overbought
        if not macro_uptrend or latest['rsi_14'] > self.genome['rsi_overbought']:
            return "SELL"
            
        return "HOLD"


class BullIsland(BaseIsland):
    def __init__(self, population_size=50):
        # Initialize the island with its name and population count
        super().__init__(name="Bull", population_size=population_size)
        
    def _initialize_population(self):
        # Spawn the initial random generation of Bull bots
        return [BullBot() for _ in range(self.population_size)]