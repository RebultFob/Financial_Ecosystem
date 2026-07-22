import random
from .base_island import BaseBot, BaseIsland, get_master_genome_template

class ScoutBot(BaseBot):
    def __init__(self, genome=None):
        if genome is None:
            # Seed Gen 0 with Scout strategy biases
            genome = get_master_genome_template()
            genome.update({
                'max_debt_to_equity': 0.8,        # Strict fundamental balance sheet gate
                'rsi_oversold': 25,               # Demands deeper value dips
                'stop_loss_pct': 0.08,            # Wider stop to tolerate value accumulation
                'position_size_pct': 0.12
            })
        
        super().__init__(genome=genome)
        if genome is None:
            self.lineage = "Scout_Native"

    def generate_signal(self, market_slice) -> str:
        """
        Executes Scout logic: Buys fundamentally superior balance sheets, sells on deterioration.
        Expects PIT fundamental columns: 'debt_to_equity', 'current_ratio', 'fcf_yield'
        """
        if market_slice.empty or 'debt_to_equity' not in market_slice.columns:
            return "HOLD"
            
        latest = market_slice.iloc[-1]
        
        # Ensure we don't crash on NaN (missing filings)
        d_e = latest.get('debt_to_equity', 999.0)
        curr_ratio = latest.get('current_ratio', 0.0)
        fcf = latest.get('fcf_yield', -999.0)
        
        # BUY LOGIC: Perfect balance sheet health passing all mutated thresholds
        if (d_e < self.genome['max_debt_to_equity'] and 
            curr_ratio > self.genome['min_current_ratio'] and 
            fcf > self.genome['min_fcf_yield']):
            return "BUY"
            
        # SELL LOGIC: If the fundamental thesis breaks (debt spikes or cash dries up)
        if d_e > (self.genome['max_debt_to_equity'] * 1.5) or curr_ratio < 1.0:
            return "SELL"
            
        return "HOLD"

class ScoutIsland(BaseIsland):
    def __init__(self, population_size=50):
        super().__init__(name="Scout", population_size=population_size)
        
    def _initialize_population(self):
        return [ScoutBot() for _ in range(self.population_size)]