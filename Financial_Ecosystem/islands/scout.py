import random
from .base_island import BaseBot, BaseIsland, get_master_genome_template

class ScoutBot(BaseBot):
    def __init__(self, genome=None, initial_capital=100000.0):
        if genome is None:
            genome = get_master_genome_template()
            # Gen 0 Bias: Smaller position sizing and diversified indicator thresholds
            genome['position_size_pct'] = round(random.uniform(0.05, 0.15), 2)
            genome['rsi_oversold'] = random.randint(20, 35)
            genome['rsi_overbought'] = random.randint(65, 80)
            
        super().__init__(genome=genome, initial_capital=initial_capital)
        self.lineage = "Scout-Native"

class ScoutIsland(BaseIsland):
    def __init__(self, population_size=50):
        super().__init__(name="Scout", population_size=population_size)
        
    def _initialize_population(self):
        return [ScoutBot() for _ in range(self.population_size)]