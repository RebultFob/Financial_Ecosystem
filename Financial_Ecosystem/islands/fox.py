import random
from .base_island import BaseBot, BaseIsland, get_master_genome_template

class FoxBot(BaseBot):
    def __init__(self, genome=None):
        if genome is None:
            # Seed Gen 0 with Fox strategy biases
            genome = get_master_genome_template()
            genome.update({
                'volume_spike_multiplier': 2.5,   # Highly sensitive to volume surges
                'price_expansion_min': 0.015,     # Triggers on 1.5%+ price moves
                'hold_duration': 3,               # Fast trade rotation
                'position_size_pct': 0.20
            })
        
        super().__init__(genome=genome)
        if genome is None:
            self.lineage = "Fox_Native"

    def generate_signal(self, market_slice) -> str:
        """
        Executes Fox logic: Buys massive volume anomalies, holds for a mutated window, and dumps.
        Expects featurized columns: 'volume_ratio', 'close', 'open'
        """
        if market_slice.empty:
            return "HOLD"
            
        latest = market_slice.iloc[-1]
        
        daily_return = (latest['close'] - latest['open']) / latest['open']
        
        # BUY LOGIC: Massive, anomalous volume accompanied by severe price expansion
        if (latest['volume_ratio'] > self.genome['volume_spike_multiplier'] and 
            daily_return > self.genome['price_expansion_min']):
            self.days_held = 0 # Reset holding counter on signal
            return "BUY"
            
        # SELL LOGIC: The Fox operates on a strict time-decay exit strategy to protect capital
        if self.days_held > int(self.genome['hold_duration']):
            self.days_held = 0
            return "SELL"
            
        # Increment holding counter if we assume we are in a position
        self.days_held += 1 
        return "HOLD"

class FoxIsland(BaseIsland):
    def __init__(self, population_size=50):
        super().__init__(name="Fox", population_size=population_size)
        
    def _initialize_population(self):
        return [FoxBot() for _ in range(self.population_size)]